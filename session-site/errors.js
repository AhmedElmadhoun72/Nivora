// Never expose arbitrary exception messages: libraries can include private input.
export function telegramError(error) {
  const raw = typeof error?.errorMessage === 'string' ? error.errorMessage : '';
  const code = /^[A-Z_0-9]+$/.test(raw) ? raw : '';
  if (/^(FLOOD_WAIT|FLOOD_PREMIUM_WAIT|PHONE_NUMBER_FLOOD)/.test(code))
    return 'طلب تليجرام الانتظار قبل المحاولة مجددًا. انتظر ثم حاول لاحقًا. (FLOOD_WAIT)';
  const messages = {
    API_ID_INVALID: 'بيانات API ID وAPI Hash غير متطابقة أو غير صحيحة. تحقق منهما ثم حاول مجددًا. (API_ID_INVALID)',
    API_ID_PUBLISHED_FLOOD: 'تليجرام قيّد بيانات API هذه. تحقق منها في my.telegram.org. (API_ID_PUBLISHED_FLOOD)',
    PHONE_NUMBER_INVALID: 'رقم الهاتف غير صحيح. أدخله مع مفتاح الدولة، مثل +970. (PHONE_NUMBER_INVALID)',
    PHONE_NUMBER_BANNED: 'أبلغ تليجرام أن رقم الهاتف محظور. (PHONE_NUMBER_BANNED)',
    PHONE_NUMBER_UNOCCUPIED: 'لا يوجد حساب تليجرام مرتبط بهذا الرقم. (PHONE_NUMBER_UNOCCUPIED)',
    PHONE_CODE_INVALID: 'الرمز غير صحيح، حاول مرة أخرى. (PHONE_CODE_INVALID)',
    PHONE_CODE_EXPIRED: 'انتهت صلاحية الرمز. أعد المحاولة للحصول على رمز جديد. (PHONE_CODE_EXPIRED)',
    PASSWORD_HASH_INVALID: 'كلمة مرور التحقق بخطوتين غير صحيحة. (PASSWORD_HASH_INVALID)',
  };
  if (messages[code]) return messages[code];
  if (code) return `تليجرام رفض الطلب. رمز التشخيص: ${code}`;
  if (error?.name === 'TelegramConnectionError')
    return 'لا يستطيع متصفحك الوصول إلى تليجرام. افتح المعاينة في Chrome خارج التطبيق، أو جرّب شبكة أخرى. لا تعِد إدخال الرمز مرات كثيرة. (TELEGRAM_UNREACHABLE)';
  const name = ['TypeError', 'ReferenceError', 'NetworkError', 'SecurityError', 'NotSupportedError', 'TimeoutError'].includes(error?.name) ? error.name : 'CONNECTION_FAILED';
  return `تعذّر الاتصال بتليجرام. جرّب فتح الصفحة في متصفح Chrome مباشرة وتحقق من اتصالك. رمز التشخيص: ${name}`;
}
