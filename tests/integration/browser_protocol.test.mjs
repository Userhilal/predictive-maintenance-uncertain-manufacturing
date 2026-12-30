/* SIMULATED transport only: none of these results establishes a UI acceptance pass. */
import test from "node:test";
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import {connectProtocol} from "../../scripts/browser_protocol.mjs";

class FakeSocket extends EventTarget {
  static latest;
  readyState = 0;
  sent = [];
  constructor() { super(); FakeSocket.latest = this; }
  open() { this.readyState = 1; this.dispatchEvent(new Event("open")); }
  send(text) { this.sent.push(JSON.parse(text)); }
  message(message) { this.dispatchEvent(Object.assign(new Event("message"), {data: JSON.stringify(message)})); }
  close() { this.readyState = 3; this.dispatchEvent(Object.assign(new Event("close"), {code: 1000})); }
}

async function connected(options = {}) {
  const promise = connectProtocol("ws://software-fixture", {WebSocketClass: FakeSocket, openTimeout: 30, commandTimeout: 30, ...options});
  const socket = FakeSocket.latest;
  socket.open();
  return {protocol: await promise, socket};
}

test("opening has a bounded timeout and closes the socket", async () => {
  await assert.rejects(connectProtocol("ws://fixture", {WebSocketClass: FakeSocket, openTimeout: 10}), /did not open within 10 ms/);
  assert.equal(FakeSocket.latest.readyState, 3);
});

test("connection error before opening rejects immediately", async () => {
  const promise = connectProtocol("ws://fixture", {WebSocketClass: FakeSocket, openTimeout: 1000});
  FakeSocket.latest.dispatchEvent(new Event("error"));
  await assert.rejects(promise, /connection failed/);
});

test("close before opening rejects immediately", async () => {
  const promise = connectProtocol("ws://fixture", {WebSocketClass: FakeSocket, openTimeout: 1000});
  FakeSocket.latest.close();
  await assert.rejects(promise, /WebSocket closed/);
});

test("command replies match ids and events stay separate", async () => {
  const events = [], {protocol, socket} = await connected({onEvent: value => events.push(value)});
  const one = protocol.send("Page.enable"), two = protocol.send("Runtime.enable");
  socket.message({method: "Network.loadingFinished", params: {requestId: "fixture"}});
  socket.message({id: socket.sent[1].id, result: {second: true}});
  socket.message({id: socket.sent[0].id, result: {first: true}});
  assert.deepEqual(await Promise.all([one, two]), [{first: true}, {second: true}]);
  assert.equal(events.length, 1);
  protocol.close();
});

test("disconnect rejects every in-flight command and future commands", async () => {
  const {protocol, socket} = await connected();
  const waiting = Promise.allSettled([protocol.send("Page.enable"), protocol.send("Runtime.enable")]);
  socket.close();
  assert.ok((await waiting).every(row => row.status === "rejected" && /WebSocket closed/.test(row.reason.message)));
  await assert.rejects(protocol.send("DOM.enable"), /WebSocket closed/);
  protocol.close();
});

test("timed out command names its method and ignores a late reply", async () => {
  const {protocol, socket} = await connected();
  await assert.rejects(protocol.send("Runtime.evaluate", {}, 10), /Runtime.evaluate timed out after 10 ms/);
  socket.message({id: socket.sent[0].id, result: {late: true}});
  const next = protocol.send("Page.enable");
  socket.message({id: socket.sent[1].id, result: {ok: true}});
  assert.deepEqual(await next, {ok: true});
  protocol.close();
});

test("protocol errors and failed writes become command rejections", async () => {
  const {protocol, socket} = await connected();
  const pending = protocol.send("Page.navigate");
  socket.message({id: socket.sent[0].id, error: {message: "fixture failure"}});
  await assert.rejects(pending, /Page.navigate: fixture failure/);
  socket.send = () => { throw new Error("fixture write error"); };
  await assert.rejects(protocol.send("DOM.enable"), /DOM.enable could not be sent/);
  protocol.close();
});

test("invalid messages reject pending commands rather than throwing in an event handler", async () => {
  const {protocol, socket} = await connected();
  const waiting = protocol.send("Page.enable");
  socket.dispatchEvent(Object.assign(new Event("message"), {data: "not json"}));
  await assert.rejects(waiting, /invalid protocol message/);
  protocol.close();
});

test("explicit cleanup rejects outstanding work", async () => {
  const {protocol, socket} = await connected();
  const waiting = protocol.send("Page.enable");
  protocol.close();
  await assert.rejects(waiting, /disposed/);
  assert.equal(socket.readyState, 3);
});

test("an unanswered top-level await produces an explicit timeout, never exit 13", () => {
  const module = new URL("../../scripts/browser_protocol.mjs", import.meta.url).href;
  const source = `import {connectProtocol} from ${JSON.stringify(module)};
    class SilentSocket extends EventTarget { close() {} }
    await connectProtocol('ws://fixture', {WebSocketClass: SilentSocket, openTimeout: 10});`;
  const result = spawnSync(process.execPath, ["--input-type=module", "-e", source], {encoding: "utf8", timeout: 3000, windowsHide: true});
  assert.equal(result.status, 1);
  assert.match(result.stderr, /did not open within 10 ms/);
});
