/** Verify that this browser can reach Telegram's WebSocket endpoint.
 * This preflight sends no account information. */
export function checkTelegramConnection({ WebSocketImpl = globalThis.WebSocket, timeoutMs = 8000 } = {}) {
  return new Promise((resolve, reject) => {
    let socket;
    let settled = false;
    let timer;
    const finish = (ok) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (socket) {
        socket.onopen = socket.onerror = socket.onclose = null;
        try { socket.close(); } catch (_) { /* no live socket */ }
      }
      if (ok) resolve();
      else reject(Object.assign(new Error('Telegram transport unavailable'), { name: 'TelegramConnectionError' }));
    };
    try {
      socket = new WebSocketImpl('wss://vesta.web.telegram.org/apiws', 'binary');
      socket.onopen = () => finish(true);
      socket.onerror = () => finish(false);
      socket.onclose = () => finish(false);
      timer = setTimeout(() => finish(false), timeoutMs);
    } catch (_) { finish(false); }
  });
}
