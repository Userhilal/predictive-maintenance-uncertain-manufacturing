/* Bounded CDP transport. Test doubles verify transport failures, never UI acceptance. */
export async function connectProtocol(address, {WebSocketClass = WebSocket, openTimeout = 10000,
  commandTimeout = 60000, onEvent = () => {}} = {}) {
  const socket = new WebSocketClass(address), waiting = new Map();
  let last = 0, stopped = null, timer;
  let opened, refused;
  const ready = new Promise((resolve, reject) => { opened = resolve; refused = reject; });
  const stop = error => {
    if (stopped) return;
    stopped = error;
    clearTimeout(timer);
    refused(error);
    for (const {reject, timeout} of waiting.values()) {
      clearTimeout(timeout);
      reject(error);
    }
    waiting.clear();
  };
  const onOpen = () => { clearTimeout(timer); opened(); };
  const onError = () => stop(new Error("CDP WebSocket connection failed."));
  const onClose = event => stop(new Error(`CDP WebSocket closed (code ${event.code ?? "unknown"}).`));
  const onMessage = ({data}) => {
    try {
      const message = JSON.parse(data);
      if (message.id !== undefined) {
        const pending = waiting.get(message.id);
        if (!pending) return; // A timed-out command may have a late reply.
        waiting.delete(message.id);
        clearTimeout(pending.timeout);
        if (message.error) pending.reject(new Error(`CDP ${pending.method}: ${message.error.message}`));
        else pending.resolve(message.result);
      } else onEvent(message);
    } catch {
      stop(new Error("CDP received an invalid protocol message or event."));
    }
  };
  socket.addEventListener("open", onOpen);
  socket.addEventListener("error", onError);
  socket.addEventListener("close", onClose);
  socket.addEventListener("message", onMessage);
  // Keep this timer referenced: an unresolved top-level await otherwise exits Node with code 13.
  timer = setTimeout(() => stop(new Error(`CDP WebSocket did not open within ${openTimeout} ms.`)), openTimeout);
  const dispose = () => {
    stop(new Error("CDP connection disposed."));
    for (const [name, listener] of [["open", onOpen], ["error", onError], ["close", onClose], ["message", onMessage]])
      socket.removeEventListener(name, listener);
    try { socket.close(); } catch { /* Already closed or opening. */ }
  };
  try { await ready; } catch (error) { dispose(); throw error; }
  return {
    send(method, params = {}, timeoutMs = commandTimeout) {
      if (stopped) return Promise.reject(stopped);
      if (socket.readyState !== 1) return Promise.reject(new Error("CDP WebSocket is not open."));
      return new Promise((resolve, reject) => {
        const id = ++last;
        const timeout = setTimeout(() => {
          waiting.delete(id);
          reject(new Error(`CDP ${method} timed out after ${timeoutMs} ms.`));
        }, timeoutMs);
        waiting.set(id, {resolve, reject, timeout, method});
        try { socket.send(JSON.stringify({id, method, params})); }
        catch (error) { waiting.delete(id); clearTimeout(timeout); reject(new Error(`CDP ${method} could not be sent.`, {cause: error})); }
      });
    },
    close: dispose,
  };
}
