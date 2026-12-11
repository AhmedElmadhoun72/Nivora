import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkTelegramConnection } from './network.js';

class FakeSocket {
  constructor(url, protocol) {
    assert.equal(url, 'wss://vesta.web.telegram.org/apiws');
    assert.equal(protocol, 'binary');
    FakeSocket.last = this;
  }
  close() { this.closed = true; }
}

test('preflight succeeds and closes its temporary socket', async () => {
  const result = checkTelegramConnection({ WebSocketImpl: FakeSocket });
  FakeSocket.last.onopen();
  await result;
  assert.equal(FakeSocket.last.closed, true);
});
test('preflight fails safely when connection cannot be opened', async () => {
  const result = checkTelegramConnection({ WebSocketImpl: FakeSocket });
  FakeSocket.last.onerror();
  await assert.rejects(result, { name:'TelegramConnectionError' });
  assert.equal(FakeSocket.last.closed, true);
});
test('preflight times out rather than hanging', async () => {
  await assert.rejects(checkTelegramConnection({ WebSocketImpl: FakeSocket, timeoutMs: 5 }), { name:'TelegramConnectionError' });
});
