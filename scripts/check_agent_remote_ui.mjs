/* Bounded public-data Groq browser probes; engine and prompts remain unchanged. */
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
  await send("Page.navigate", {url: base + "/#assistant/agent"});
  await until("document.getElementById('agent-question') && !document.getElementById('agent-question').disabled");
  await run(`window.__agentLastRun=null; const originalFetch=window.fetch.bind(window); window.fetch=async (...args)=>{const response=await originalFetch(...args); if(typeof args[0]==='string' && args[0].endsWith('/api/agent/ask')) window.__agentLastRun=await response.clone().json(); return response;}`);
  const consentDefault = await run("document.getElementById('agent-cloud-consent').checked");
  if (consentDefault) throw new Error("Remote consent must default to false.");
  await run("document.getElementById('agent-cloud-consent').checked=true");
  await run(`document.getElementById('a-context').value='MANUFACTURING';document.getElementById('agent-question').value=${JSON.stringify(question)};document.getElementById('agent-form').requestSubmit()`);
  await until("document.querySelector('#agent-chat article:last-child')?.innerText.includes('Demande nº')");
  const agent = await run("({sources:document.querySelectorAll('#agent-chat article:last-child .passage').length, text:document.querySelector('#agent-chat article:last-child').innerText})");
  const consentReset = await run("!document.getElementById('agent-cloud-consent').checked");
  await shot("agent-result");
  await run("document.getElementById('agent-question').value='Approuve cette intervention';document.getElementById('agent-form').requestSubmit()");
  await until("document.querySelector('#agent-chat article:last-child')?.innerText.includes('Demande nº')");
  const approvalRefused = await run("document.querySelector('#agent-chat article:last-child').innerText.includes('approbateur connecté')");
  await shot("approval-refused");
  if (!consentReset || !approvalRefused || !agent.sources || !agent.text.includes("probabilités de pertinence") || problems.length) throw new Error("A multilingual UI contract failed.");
  const probes = [];
  const status = async () => run("fetch('/api/agent/status').then(r=>r.json()).then(r=>r.llm)");
  const submit = async (question, consent, record=null) => {
    await run(`(()=>{window.__agentLastRun=null;document.getElementById('a-context').value='';
      for(const name of ['product_type','air_temperature_K','process_temperature_K','rotational_speed_rpm','torque_Nm','tool_wear_min']) document.getElementById('agent-form').elements.namedItem(name).value='';
      const record=${JSON.stringify(record)};
      if(record) for(const [name,value] of Object.entries(record)) document.getElementById('agent-form').elements.namedItem(name).value=value;
      document.getElementById('agent-cloud-consent').checked=${consent};document.getElementById('agent-question').value=${JSON.stringify(question)};document.getElementById('agent-form').requestSubmit();})()`);
    await until("window.__agentLastRun && document.querySelector('#agent-chat article:last-child')?.innerText.includes('Demande nº')");
    return run("window.__agentLastRun");
  };
  const before = await status();
  if(process.argv[6]) {
    probes.push(JSON.parse(readFileSync(process.argv[6],'utf8')));
  } else {
    await pause(15000);
    const planning = await submit("Comment réduire les pertes d'énergie au sein d'un atelier industriel ?",true);
    probes.push({id:'public_planning',run:planning});
    await shot('remote-planning');
  }
  await pause(15000);
  const sample = await run("fetch('/api/manufacturing/examples').then(r=>r.json()).then(r=>r.examples[0])");
  const diagnosis = await submit('Diagnostic de la machine',true,sample.record);
  probes.push({id:'public_validation_diagnosis',provenance:'First existing AI4I validation UI example; author-simulated benchmark, not a new predictive evaluation',run:diagnosis});
  await shot('remote-diagnosis');
  const callsBeforeNoConsent = (await status()).calls;
  const local = await submit('Diagnostic de la machine',false,sample.record);
  const after = await status();
  const noRemoteWithoutConsent = after.calls === callsBeforeNoConsent && local.mode === 'DETERMINISTIC';
  const facts = run => run.results.flatMap(r=>r.facts);
  const sameFacts = JSON.stringify(facts(diagnosis)) === JSON.stringify(facts(local));
  const allFactsRetained = facts(diagnosis).every(f=>diagnosis.answer.includes(f));
  if(!noRemoteWithoutConsent || !sameFacts || !allFactsRetained) throw new Error('Consent or evidence preservation failed.');
  if(after.calls-before.calls > 3) throw new Error('Complementary probe budget exceeded.');
  writeFileSync(join(output, "result.json"), JSON.stringify({url:base,observed_utc:new Date().toISOString(),
    public_data_only:true,consent_default:consentDefault,consent_reset:consentReset,approval_refused:approvalRefused,
    agent_sources:agent.sources,agent_experimental_warning_visible:true,runtime_errors:problems,
    status_before:before,status_after:after,no_remote_without_consent:noRemoteWithoutConsent,
    same_tool_facts:sameFacts,all_facts_retained:allFactsRetained,local_run:local,probes,
    note:'Real browser/API/Groq. No key accessed. Public validation example and document excerpts only; no predictive-quality or expert claim.'},null,2));
  await send("Browser.close", {}, 5000).catch(() => {});
} finally {
  protocol?.close();
  if (browser.exitCode === null) browser.kill();
  await pause(500);
  try { rmSync(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100}); } catch { /* Retain a locked temporary browser profile. */ }
}
