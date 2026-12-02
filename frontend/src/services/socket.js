import { WEBSOCKET_BASE_URL } from './api';

/**
 * Open an authenticated WebSocket that reconnects with exponential backoff.
 *
 * `onStatus` receives 'connecting' | 'open' | 'reconnecting' | 'denied' | 'closed'.
 * Heartbeat `{type: 'ping'}` messages are consumed here and never reach `onMessage`.
 * Returns `{ close }`; closing while the socket is still connecting is deferred until it opens,
 * which avoids the browser's "closed before the connection is established" warning (React StrictMode
 * mounts, unmounts and mounts again in development).
 */
export function createSocket(path, { onMessage, onStatus }) {
  let socket = null;
  let attempts = 0;
  let stopped = false;
  let timer = null;

  const connect = () => {
    onStatus?.(attempts ? 'reconnecting' : 'connecting');
    const token = localStorage.getItem('access_token') || '';
    socket = new WebSocket(`${WEBSOCKET_BASE_URL}${path}?token=${encodeURIComponent(token)}`);
    socket.onopen = () => {
      attempts = 0;
      onStatus?.('open');
    };
    socket.onmessage = (message) => {
      let payload;
      try { payload = JSON.parse(message.data); } catch { return; }
      if (payload?.type === 'ping') return;
      onMessage?.(payload);
    };
    socket.onclose = (event) => {
      if (stopped) return;
      // 1008 means the server refused us (bad token or not the owner): retrying cannot help.
      if (event.code === 1008) {
        onStatus?.('denied');
        return;
      }
      onStatus?.('reconnecting');
      attempts += 1;
      timer = setTimeout(connect, Math.min(1000 * 2 ** attempts, 15000));
    };
    socket.onerror = () => {};
  };

  connect();

  return {
    close() {
      stopped = true;
      clearTimeout(timer);
      if (!socket) return;
      if (socket.readyState === WebSocket.CONNECTING) socket.addEventListener('open', () => socket.close(), { once: true });
      else if (socket.readyState === WebSocket.OPEN) socket.close();
      onStatus?.('closed');
    },
  };
}
