// Telegram's production IPv4 endpoints, indexed by data center. The browser
// authenticates over WebSocket, but Telethon needs the TCP address instead.
const TELEGRAM_DC = {
  1: [149, 154, 175, 53],
  2: [149, 154, 167, 51],
  3: [149, 154, 175, 100],
  4: [149, 154, 167, 91],
  5: [91, 108, 56, 130],
};

export function toTelethonSession(dcId, authKey) {
  const ip = TELEGRAM_DC[dcId];
  if (!ip || !authKey || authKey.length !== 256) throw new Error('تعذّر تجهيز الجلسة، حاول مرة أخرى.');
  // Telethon v1: >B4sH256s, followed by URL-safe base64.
  const bytes = new Uint8Array(263);
  bytes[0] = dcId;
  bytes.set(ip, 1);
  bytes[5] = 443 >> 8;
  bytes[6] = 443 & 255;
  bytes.set(authKey, 7);
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return '1' + btoa(binary).replace(/\+/g, '-').replace(/\//g, '_');
}
