import { test } from 'node:test';
import assert from 'node:assert/strict';
import { toTelethonSession } from './session.js';

test('produces the Telethon wire layout with URL-safe base64', () => {
  const auth = Uint8Array.from({length:256}, (_, i) => i);
  const value = toTelethonSession(4, auth);
  assert.equal(value[0], '1');
  assert.equal(value.length, 353);
  const decoded = Buffer.from(value.slice(1), 'base64url');
  assert.equal(decoded[0], 4);
  assert.deepEqual([...decoded.subarray(1, 5)], [149, 154, 167, 91]);
  assert.equal(decoded.readUInt16BE(5), 443);
  assert.deepEqual([...decoded.subarray(7)], [...auth]);
});
test('rejects unknown data centers and invalid keys', () => {
  assert.throws(() => toTelethonSession(6, new Uint8Array(256)));
  assert.throws(() => toTelethonSession(4, new Uint8Array(1)));
});
