/* Real agent UI smoke with per-request cloud consent; no cloud key required. */
import {spawn} from "node:child_process";
import {existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync} from "node:fs";
import {join} from "node:path";
import {tmpdir} from "node:os";
import {connectProtocol} from "./browser_protocol.mjs";

const base = process.argv[2] || "http://127.0.0.1:8766", output = process.argv[3];
if (!output) throw new Error("Pass a new output folder after the URL.");
if (existsSync(join(output, "result.json"))) throw new Error("A previous UI proof cannot be overwritten.");
mkdirSync(output, {recursive: true});
const questions = JSON.parse(readFileSync(process.argv[4] || "configs/manufacturing_rag_multilingual_dev.json", "utf8")).sets.development_fr;
const question = questions.answerable[Number(process.argv[5] || 3)].question, unsupported = questions.unsupported[1].question;
const program = [process.env.BROWSER_PATH, "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Google/Chrome/Application/chrome.exe"].filter(Boolean).find(existsSync);
if (!program) throw new Error("A real browser is required.");
const profile = mkdtempSync(join(tmpdir(), "multilingual-rag-ui-"));
const browser = spawn(program, ["--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + profile,
  "--no-first-run", "--disable-gpu", "about:blank"], {stdio: ["ignore", "ignore", "pipe"]});
let protocol;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
try {
  const address = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Browser did not start.")), 20000);
    let text = "";
    browser.once("error", reject);
    browser.stderr.on("data", chunk => {
      text += chunk;
      const found = text.match(/ws:\/\/\S+/);
      if (found) { clearTimeout(timer); resolve(found[0]); }
    });
  });
  const pages = await (await fetch("http://" + new URL(address).host + "/json/list")).json();
  const problems = [];
  protocol = await connectProtocol(pages.find(p => p.type === "page").webSocketDebuggerUrl, {onEvent: event => {
    if (event.method === "Runtime.exceptionThrown") problems.push(event.params.exceptionDetails.text);
  }});
  const send = protocol.send;
  const run = async expression => {
    const r = await send("Runtime.evaluate", {expression, awaitPromise: true, returnByValue: true});
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  const until = async expression => {
    const deadline = Date.now() + 90000;
    while (Date.now() < deadline) { if (await run(expression)) return; await pause(100); }
    throw new Error("UI condition not observed: " + expression);
  };
  const shot = async name => {
    const r = await send("Page.captureScreenshot", {format: "png", captureBeyondViewport: true});
    writeFileSync(join(output, name + ".png"), Buffer.from(r.data, "base64"));
  };
  await send("Page.enable"); await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", {width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false});
  await send("Page.navigate", {url:base});
  await until("document.getElementById('agent-question') && !document.getElementById('agent-question').disabled");
  if(process.argv.includes('--survival-only')) {
    await run("location.hash='fleet'");
    await until("document.getElementById('fleet-step')?.options.length>0");
    await run("document.getElementById('fleet-form').requestSubmit()");
    await until("document.getElementById('survival-view').innerText.includes('pas un intervalle de confiance')");
    await shot('survival-quantiles');
    if(problems.length) throw new Error('Survival UI runtime error');
    writeFileSync(join(output,'result.json'),JSON.stringify({url:base,observed_utc:new Date().toISOString(),
      quantiles_not_confidence_interval:true,uncalibrated_warning_visible:true,runtime_errors:problems,
      source:'First existing authorized fleet replay row, local only; identifiers omitted from JSON'},null,2));
  } else {
  const saved = await run(`(async()=>{ const sample=(await (await fetch('/api/manufacturing/examples')).json()).examples[0];
    return (await fetch('/api/manufacturing/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({record:sample.record})})).json(); })()`);
  await run(`location.hash='diagnosis/${saved.id}'`);
  await until("document.querySelector('.simulation')");
  await run(`document.querySelector('#steps button[data-step="2"]').click();document.querySelector('.simulation').open=true;document.querySelectorAll('.mode details').forEach(d=>d.open=true)`);
  const wording = await run("document.getElementById('step-2-title').parentElement.innerText");
  const accessible = await run("document.querySelectorAll('.push[role=img][aria-label]').length");
  if(!accessible) throw new Error('No accessible contributions');
  await shot('contributions');
  await run("document.getElementById('s-tool_wear_min').value='';document.querySelector('.simulation form').requestSubmit()");
  await until("document.querySelector('.simulation .message').innerText.includes('Saisissez un nombre')");
  const blankRejected=true;
  await run("document.getElementById('s-tool_wear_min').value='-1';document.querySelector('.simulation form').requestSubmit()");
  await until("document.querySelector('.simulation .message').innerText.includes('valeur positive')");
  const negativeRejected=true;
  await run(`document.getElementById('s-tool_wear_min').value=${saved.record.tool_wear_min};document.getElementById('s-torque_Nm').value='500';document.querySelector('.simulation form').requestSubmit()`);
  await until("document.querySelector('.simulation').innerText.includes('Score non') || document.querySelector('.simulation').innerText.includes('Hors du domaine du modèle : il ne se prononce pas')");
  const abstained=await run("document.querySelector('.simulation').innerText.includes('Hors du domaine du modèle : il ne se prononce pas')");
  await shot('what-if-abstention');
  const agent = await run(`fetch('/api/agent/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:'Diagnostic de la machine',record:${JSON.stringify(saved.record)},cloud_consent:false})}).then(r=>r.json())`);
  const scope = agent.uncertainty.items.some(d=>d.kind==='EXPLANATION_SCOPE');
  if(!scope || !abstained || problems.length) throw new Error('XAI scope/abstention check failed');
  writeFileSync(join(output,'result.json'),JSON.stringify({url:base,observed_utc:new Date().toISOString(),
    source:'First existing validation UI example; hypothetical negative/missing/OOD scenarios, not industrial observations',
    accessible_contributions:accessible,blank_rejected:blankRejected,negative_rejected:negativeRejected,ood_abstention:abstained,
    agent_explanation_scope:scope,agent_mode:agent.mode,runtime_errors:problems},null,2));
  }
  await send("Browser.close", {}, 5000).catch(() => {});
} finally {
  protocol?.close();
  if (browser.exitCode === null) browser.kill();
  await pause(500);
  try { rmSync(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100}); } catch { /* Retain a locked temporary browser profile. */ }
}
