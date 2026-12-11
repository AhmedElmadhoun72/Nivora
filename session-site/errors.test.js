import { test } from 'node:test';
import assert from 'node:assert/strict';
import { telegramError } from './errors.js';

test('diagnoses common Telegram errors without exposing private inputs', () => {
  assert.match(telegramError({errorMessage:'API_ID_INVALID'}), /API_ID_INVALID/);
  assert.match(telegramError({errorMessage:'FLOOD_WAIT_50'}), /FLOOD_WAIT/);
  assert.match(telegramError({errorMessage:'PHONE_NUMBER_INVALID'}), /PHONE_NUMBER_INVALID/);
  assert.match(telegramError({name:'TypeError'}), /TypeError/);
  const privateString='secret phone and code';
  assert.doesNotMatch(telegramError({message:privateString,errorMessage:privateString}), /secret|phone and code/);
});
