// Number and date formatting. Every number a user sees goes through here, so units and
// signs are consistent (SPEC 12.4: numbers with units and signs).

// The real minus sign (U+2212) lines up with "+" in tabular figures; a hyphen is narrower.
export const MINUS = '−';

// Market times are shown in New York time until accounts exist (Phase 2 adds the user's zone).
export const DEFAULT_TZ = 'America/New_York';

function withSign(n: number, text: string): string {
  if (n > 0) return `+${text}`;
  if (n < 0) return `${MINUS}${text}`;
  return text;
}

// 345.87 -> "$345.87", 1234.5 -> "$1,234.50"
export function formatPrice(n: number): string {
  return `$${Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

// A fraction to a signed percent. 0.0124 -> "+1.24%", -0.0621 -> "−6.21%", 0 -> "0.00%".
export function formatChangePct(fraction: number, digits = 2): string {
  const pct = Math.abs(fraction * 100).toFixed(digits);
  // Round first so -0.00001 does not print as "−0.00%".
  const rounded = Number((fraction * 100).toFixed(digits));
  return withSign(rounded, `${pct}%`);
}

// Signed dollar change. 4.1 -> "+$4.10", -12 -> "−$12.00"
export function formatChangeMoney(n: number): string {
  const rounded = Number(n.toFixed(2));
  return withSign(rounded, formatPrice(n));
}

// Large dollar amounts. 94_900_000_000 -> "$94.9B", 2_100_000 -> "$2.1M", 250_000 -> "$250K"
export function formatCompactMoney(n: number): string {
  const abs = Math.abs(n);
  const sign = n < 0 ? MINUS : '';
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(1)}T`;
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(1)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(1)}M`;
  if (abs >= 1e3) return `${sign}$${Math.round(abs / 1e3)}K`;
  return `${sign}$${abs.toFixed(0)}`;
}

// Calendar parts of an instant in a time zone, using the built-in Intl support.
function partsIn(date: Date, tz: string) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: tz,
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  }).formatToParts(date);
  const get = (type: Intl.DateTimeFormatPartTypes) => parts.find((p) => p.type === type)?.value ?? '';
  return {
    year: Number(get('year')),
    month: get('month'),
    day: Number(get('day')),
    weekday: get('weekday'),
    hour: get('hour'),
    minute: get('minute'),
    dayPeriod: get('dayPeriod').toUpperCase(),
  };
}

// A key like "2026-Dec-7" that is equal for two instants on the same local calendar day.
function dayKey(date: Date, tz: string): string {
  const p = partsIn(date, tz);
  return `${p.year}-${p.month}-${p.day}`;
}

// Day headings in the Updates list: "Today", "Yesterday", or "Tue Dec 1".
export function formatDayHeading(date: Date, now: Date, tz = DEFAULT_TZ): string {
  if (dayKey(date, tz) === dayKey(now, tz)) return 'Today';
  // 24 hours earlier is always on the previous calendar day, even across daylight saving.
  if (dayKey(date, tz) === dayKey(new Date(now.getTime() - 86_400_000), tz)) return 'Yesterday';
  const p = partsIn(date, tz);
  return `${p.weekday} ${p.month} ${p.day}`;
}

// The date at the top of each tab, like a newspaper: "Tuesday, December 8".
export function formatDateline(date: Date, tz = DEFAULT_TZ): string {
  return new Intl.DateTimeFormat('en-US', { timeZone: tz, weekday: 'long', month: 'long', day: 'numeric' }).format(date);
}

// "Dec 1" or, in another year, "Dec 1, 2025".
export function formatDate(date: Date, now: Date, tz = DEFAULT_TZ): string {
  const p = partsIn(date, tz);
  const sameYear = p.year === partsIn(now, tz).year;
  return sameYear ? `${p.month} ${p.day}` : `${p.month} ${p.day}, ${p.year}`;
}

// "9:42 AM"
export function formatTime(date: Date, tz = DEFAULT_TZ): string {
  const p = partsIn(date, tz);
  return `${p.hour}:${p.minute} ${p.dayPeriod}`;
}

// Short age for list rows: "now", "5m", "2h", "3d", then the date.
export function formatAge(date: Date, now: Date, tz = DEFAULT_TZ): string {
  const minutes = Math.floor((now.getTime() - date.getTime()) / 60_000);
  if (minutes < 1) return 'now';
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d`;
  return formatDate(date, now, tz);
}
