/* Dates and numbers, the Icelandic way. Browsers' own support for Icelandic varies. */

const MONTHS =
  'janúar febrúar mars apríl maí júní júlí ágúst september október nóvember desember'.split(' ')
const WEEKDAYS =
  'sunnudagur mánudagur þriðjudagur miðvikudagur fimmtudagur föstudagur laugardagur'.split(' ')
const DAY_MS = 24 * 60 * 60 * 1000

const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** Iceland is on UTC all year round, so the dates are read as UTC wherever the reader is */
const dayNumber = (date: Date) => Math.floor(date.getTime() / DAY_MS)

const monthName = (date: Date) => MONTHS[date.getUTCMonth()] ?? ''

function relativeDay(date: Date, now: Date): string | null {
  const age = dayNumber(now) - dayNumber(date)
  return age === 0 ? 'Í dag' : age === 1 ? 'Í gær' : null
}

/** "Í dag", "Mánudagur 21. desember" or "21. desember 2025" */
export function formatDay(iso: string, now = new Date()): string {
  const date = new Date(iso)
  const day = `${date.getUTCDate()}. ${monthName(date)}`
  if (date.getUTCFullYear() !== now.getUTCFullYear()) return `${day} ${date.getUTCFullYear()}`
  return relativeDay(date, now) ?? `${capitalize(WEEKDAYS[date.getUTCDay()] ?? '')} ${day}`
}

/** "Í dag", "21. des" or "21. des 2025" */
export function formatShortDay(iso: string, now = new Date()): string {
  const date = new Date(iso)
  const day = `${date.getUTCDate()}. ${monthName(date).slice(0, 3)}`
  if (date.getUTCFullYear() !== now.getUTCFullYear()) return `${day} ${date.getUTCFullYear()}`
  return relativeDay(date, now) ?? day
}

/** "28.12.2026" */
export function formatNumericDay(iso: string): string {
  const date = new Date(iso)
  return [date.getUTCDate(), date.getUTCMonth() + 1, date.getUTCFullYear()].join('.')
}

/** "14:05" */
export const formatTime = (iso: string) => new Date(iso).toISOString().slice(11, 16)

/** 1234.5 becomes "1.234,5" */
export function formatNumber(value: number | string): string {
  const [whole = '', decimals] = String(value).split('.')
  return whole.replace(/\B(?=(\d{3})+$)/g, '.') + (decimals ? ',' + decimals : '')
}

/** "576", or "um 10¹²" for numbers that are too large to grasp */
export function formatApproximately(n: number): string {
  if (n < 1e9) return formatNumber(Math.round(n))
  const exponent = [...String(Math.round(Math.log10(n)))]
  return 'um 10' + exponent.map((digit) => '⁰¹²³⁴⁵⁶⁷⁸⁹'[Number(digit)]).join('')
}

/** "1 frétt", "2 fréttir", "21 frétt": numbers that end in one are singular, except eleven */
export function formatArticleCount(n: number): string {
  const singular = n % 10 === 1 && n % 100 !== 11
  return `${formatNumber(n)} ${singular ? 'frétt' : 'fréttir'}`
}
