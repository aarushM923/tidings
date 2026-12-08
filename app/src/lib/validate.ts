// Input checks for forms. These are loose on purpose: the emailed or texted code is what
// proves an address or number is real.

export function looksLikeEmail(s: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s.trim());
}

// Turn a US phone number as typed into E.164 form, or null if it is not 10 digits.
// "(415) 555-0123" -> "+14155550123"; "1 415 555 0123" -> "+14155550123"
export function toE164US(typed: string): string | null {
  let digits = typed.replace(/\D/g, '');
  if (digits.length === 11 && digits.startsWith('1')) digits = digits.slice(1);
  if (digits.length !== 10) return null;
  // US area codes and exchanges never start with 0 or 1.
  if (digits[0] === '0' || digits[0] === '1' || digits[3] === '0' || digits[3] === '1') return null;
  return `+1${digits}`;
}
