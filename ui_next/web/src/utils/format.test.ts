import { describe, expect, it } from 'vitest'
import { formatArticleCount, formatDay, formatNumber, formatShortDay, formatTime } from './format'

const now = new Date('2026-12-28T12:00:00Z')

describe('dates', () => {
  it('names the last two days', () => {
    expect(formatDay('2026-12-28T00:00:00Z', now)).toBe('Í dag')
    expect(formatDay('2026-12-27T23:59:00Z', now)).toBe('Í gær')
  })
  it('gives the weekday within the year, and otherwise the year', () => {
    expect(formatDay('2026-12-21T08:00:00Z', now)).toBe('Mánudagur 21. desember')
    expect(formatDay('2025-12-21T08:00:00Z', now)).toBe('21. desember 2025')
    expect(formatShortDay('2026-05-03T08:00:00Z', now)).toBe('3. maí')
  })
  it('shows Icelandic time', () => {
    expect(formatTime('2026-12-28T17:06:15Z')).toBe('17:06')
  })
})

describe('numbers', () => {
  it('uses full stops for thousands and a comma for decimals', () => {
    expect(formatNumber(1234567.5)).toBe('1.234.567,5')
    expect(formatNumber(999)).toBe('999')
  })
  it('inflects the noun', () => {
    expect([1, 2, 11, 21, 111].map(formatArticleCount)).toEqual([
      '1 frétt',
      '2 fréttir',
      '11 fréttir',
      '21 frétt',
      '111 fréttir',
    ])
  })
})
