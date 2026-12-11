import './style.css';
import { TelegramClient } from 'telegram';
import { StringSession } from 'telegram/sessions/index.js';
import { toTelethonSession } from './session.js';
import { telegramError } from './errors.js';
import { checkTelegramConnection } from './network.js';

const $ = (id) => document.getElementById(id);
let pendingChallenge = null;
let client = null;
const show = (id, visible) => { $(id).hidden = !visible; };
const notice = (text = '') => { $('notice').textContent = text; show('notice', Boolean(text)); };
function stage(number) {
  for (const [i, id] of ['stepOne', 'stepTwo', 'stepThree'].entries()) $(id).classList.toggle('active', i + 1 === number);
  show('startForm', number === 1);
  show('challengeForm', number === 2);
  show('result', number === 3);
}
function challenge(type) {
  stage(2);
  const password = type === 'password';
  $('challengeTitle').textContent = password ? 'التحقق بخطوتين' : 'أدخل رمز التحقق';
  $('challengeHelp').textContent = password ? 'أدخل كلمة مرور التحقق بخطوتين لحساب تليجرام.' : 'افتح تليجرام وأدخل الرمز الذي وصلك.';
  $('challengeLabel').textContent = password ? 'كلمة المرور' : 'رمز التحقق';
  $('challenge').type = password ? 'password' : 'text';
  $('challenge').autocomplete = password ? 'current-password' : 'one-time-code';
  $('challenge').value = '';
  $('challenge').focus();
  return new Promise((resolve) => { pendingChallenge = resolve; });
}
$('challengeForm').addEventListener('submit', (event) => {
  event.preventDefault();
  if (!pendingChallenge) return;
  const resolve = pendingChallenge;
  pendingChallenge = null;
  const value = $('challenge').value.trim();
  $('challenge').value = '';
  resolve(value);
});
$('restart').addEventListener('click', () => location.reload());

$('startForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  notice();
  const id = $('apiId').value.trim();
  const hash = $('apiHash').value.trim();
  const phone = $('phone').value.trim();
  if (!/^\d+$/.test(id) || !/^[a-f0-9]{32}$/i.test(hash) || !/^\+[0-9]{6,15}$/.test(phone.replace(/[\s()-]/g, ''))) {
    notice('تحقق من بيانات API ورقم الهاتف مع مفتاح الدولة.');
    return;
  }
  $('startButton').disabled = true;
  $('startButton').textContent = 'جارٍ الاتصال بتليجرام...';
  try {
    await checkTelegramConnection();
    client = new TelegramClient(new StringSession(''), Number(id), hash, {
      connectionRetries: 2, requestRetries: 1, autoReconnect: false,
      floodSleepThreshold: 0, useWSS: true, securityChecks: true,
    });
    client.setLogLevel('none');
    await client.start({
      phoneNumber: phone.replace(/[\s()-]/g, ''),
      phoneCode: () => challenge('code'),
      password: () => challenge('password'),
      onError: async (error) => {
        const type = error?.errorMessage || '';
        notice(telegramError(error));
        if (type === 'PHONE_CODE_INVALID' || type === 'PASSWORD_HASH_INVALID') return false;
        return true;
      },
    });
    const key = client.session.authKey?.getKey();
    const result = toTelethonSession(client.session.dcId, key);
    $('apiHash').value = '';
    $('phone').value = '';
    $('session').value = result;
    notice();
    stage(3);
  } catch (error) {
    if ($('notice').hidden) notice(telegramError(error));
    stage(1);
  } finally {
    if (client) { try { await client.disconnect(); } catch (_) {} client = null; }
    $('startButton').disabled = false;
    $('startButton').textContent = 'إرسال رمز التحقق ←';
  }
});
$('copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('session').value);
    $('copy').textContent = 'تم النسخ ✓';
  } catch (_) {
    $('session').focus();
    $('session').select();
    notice('حدد المفتاح وانسخه يدويًا من المربع أعلاه.');
  }
});
