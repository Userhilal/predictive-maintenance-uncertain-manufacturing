/* Targeted real Edge/Chrome smoke: public document search, refusal, LangGraph UI. */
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
  await send("Page.navigate", {url: base + "/#assistant/equipment"});
  await until("document.getElementById('equipment-question') && !document.getElementById('equipment-question').disabled");
  await run(`document.getElementById('equipment-question').value=${JSON.stringify(question)}; document.getElementById('equipment-form').requestSubmit()`);
  await until("document.querySelectorAll('#equipment-chat article:last-child .passage').length > 0");
  const passageCount = await run("document.querySelectorAll('#equipment-chat article:last-child .passage').length");
  await shot("document-result");
  await run(`document.getElementById('equipment-question').value=${JSON.stringify(unsupported)}; document.getElementById('equipment-form').requestSubmit()`);
  await until("document.querySelector('#equipment-chat article:last-child').innerText.includes('Aucune recommandation vérifiée')");
  const refused = await run("document.querySelectorAll('#equipment-chat article:last-child .passage').length === 0");
  await run("location.hash='assistant/agent'");
  await until("document.getElementById('agent-question') && !document.getElementById('agent-question').disabled");
  await run(`document.getElementById('a-context').value='MANUFACTURING';document.getElementById('agent-question').value=${JSON.stringify(question)};document.getElementById('agent-form').requestSubmit()`);
  await until("document.querySelector('#agent-chat article:last-child')?.innerText.includes('Demande nº')");
  const agent = await run("({sources:document.querySelectorAll('#agent-chat article:last-child .passage').length, text:document.querySelector('#agent-chat article:last-child').innerText})");
  await shot("agent-result");
  if (!refused || !agent.sources || !agent.text.includes("probabilités de pertinence") || problems.length) throw new Error("A multilingual UI contract failed.");
  writeFileSync(join(output, "result.json"), JSON.stringify({url: base, observed_utc: new Date().toISOString(),
    public_development_query: true, passage_count: passageCount, refusal_without_passages: refused,
    agent_sources: agent.sources, agent_experimental_warning_visible: true, runtime_errors: problems,
    note: "Real browser and API; screenshots contain public text only. Not independent scientific validation."}, null, 2));
  await send("Browser.close", {}, 5000).catch(() => {});
} finally {
  protocol?.close();
  if (browser.exitCode === null) browser.kill();
  await pause(500);
  try { rmSync(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100}); } catch { /* Retain a locked temporary browser profile. */ }
}
