/* What a token is: its word class, case and other features, in words */
import type { Case, NameLink, Sentence, TextDocument, Token, TokenKind } from '@/api/types'
import { formatNumber } from '@/utils/format'
import { parseTerminal } from './terminal'
import {
  FEATURES,
  TOKEN_KIND_NAMES,
  VARIANTS,
  WORD_CATEGORIES,
  WORD_CLASSES,
  isCase,
} from './vocabulary'
import type { Colour, Feature, Highlight, WordClass } from './vocabulary'

const NUMERIC_KINDS: ReadonlySet<TokenKind> = new Set([
  'TIME',
  'DATE',
  'YEAR',
  'NUMBER',
  'PERCENT',
  'ORDINAL',
  'TIMESTAMP',
  'CURRENCY',
  'AMOUNT',
  'DATEABS',
  'DATEREL',
  'TIMESTAMPABS',
  'TIMESTAMPREL',
  'MEASUREMENT',
  'NUMWLETTER',
])

const NOUNS: ReadonlySet<string> = new Set(['kk', 'kvk', 'hk'])
const UNINFLECTED: ReadonlySet<string> = new Set(['fs', 'ao', 'eo', 'st', 'stt', 'nhm', 'uh'])

export const isPunctuation = (token: Token) => token.kind === 'PUNCTUATION'

/** A sentence as it is written */
export const sentenceText = ({ tokens }: Sentence) =>
  tokens.map(({ text, spaceBefore }) => (spaceBefore ? ' ' : '') + text).join('')

export const isNoun = (token: Token) => !!token.word && NOUNS.has(token.word.category)

export const isInflected = (token: Token) => !!token.word && !UNINFLECTED.has(token.word.category)

/** A word's lemma, with only those hyphens that are also in the text. The parser adds hyphens
    at the joints of compounds that it has split by itself, as in "tækni-vandræði", while that
    in "tarot-spil" is the author's own. */
export function writtenLemma({ text, word }: Token): string {
  let written = ''
  for (const char of word?.lemma ?? '')
    if (char !== '-' || text[written.length] === '-') written += char
  return written
}

function categoryOf(token: Token): string {
  if (isPunctuation(token)) return ''
  if (token.kind === 'PERSON') return 'person'
  const category = parseTerminal(token).category || token.word?.category
  if (category) return category
  return token.kind === 'ENTITY' ? 'entity' : token.kind === 'COMPANY' ? 'company' : ''
}

/** Null for punctuation, and for words in sentences that didn't parse */
export function wordClassOf(token: Token): WordClass | null {
  const category = categoryOf(token)
  if (isPunctuation(token) || (token.kind === 'WORD' && !category)) return null
  return WORD_CATEGORIES[category]?.wordClass ?? 'other'
}

export const wordClassName = (token: Token): string =>
  WORD_CATEGORIES[categoryOf(token)]?.name ?? TOKEN_KIND_NAMES[token.kind] ?? 'orð'

export const wordClassColour = (token: Token): Colour =>
  WORD_CLASSES[wordClassOf(token) ?? 'other'].colour

/** The case that a word stands in. Verbs and prepositions have none of their own. */
export function caseOf(token: Token): Case | null {
  const { category, variants } = parseTerminal(token)
  if (category === 'so' || category === 'fs') return null
  return variants.find(isCase) ?? null
}

export function highlightOf(token: Token): Highlight | null {
  if (token.kind === 'PERSON') return 'person'
  if (token.isPlace) return 'place'
  if (token.kind === 'ENTITY' || token.kind === 'COMPANY') return 'entity'
  return NUMERIC_KINDS.has(token.kind) ? 'number' : null
}

/** A person's name is stored in full in the nominative, even when the text says "Ragnars" */
export function nameOf(token: Token): string {
  if (token.kind === 'PERSON') return typeof token.value === 'string' ? token.value : token.text
  return token.word?.lemma ?? token.text
}

/** The people, places and other names in a text, each of them once */
export function namesIn({ paragraphs }: TextDocument): NameLink[] {
  const names = new Map<string, NameLink>()
  for (const { tokens } of paragraphs.flat())
    for (const token of tokens) {
      const kind = highlightOf(token)
      if (kind && kind !== 'number') names.set(nameOf(token), { kind, name: nameOf(token) })
    }
  return [...names.values()]
}

/** Grammatical features by name, e.g. Fall: nefnifall */
export function featuresOf(token: Token): Partial<Record<Feature, string>> {
  const { category, variants } = parseTerminal(token)
  const features: Partial<Record<Feature, string>> = {}
  // The case in a preposition's terminal is the one that it governs
  if (category === 'fs') return features
  for (const variant of variants) {
    const entry = VARIANTS[variant]
    if (entry) features[entry[0]] = entry[1]
  }
  return features
}

function valueText({ kind, value }: Token): string {
  if (Array.isArray(value)) {
    const [first, second] = value as unknown[]
    if (kind === 'AMOUNT') return `${formatNumber(String(first))} ${String(second)}`
    if (kind === 'MEASUREMENT') return `${formatNumber(String(second))} ${String(first)}`
    return kind === 'PERCENT' ? formatNumber(String(first)) + '%' : ''
  }
  if (typeof value !== 'number') return ''
  if (kind === 'PERCENT') return formatNumber(value) + '%'
  return kind === 'YEAR' ? String(value) : formatNumber(value)
}

/** Everything there is to say about a token, as labels and values */
export function describeToken(token: Token): [label: string, value: string][] {
  const facts: [string, string][] = []
  const value = valueText(token)
  if (value) facts.push(['Gildi', value])
  // Names of people aren't in the dictionary, but we know their nominative
  const lemma = token.kind === 'PERSON' ? nameOf(token) : writtenLemma(token)
  if (lemma && lemma !== token.text) facts.push(['Grunnmynd', lemma])
  const features = featuresOf(token)
  for (const feature of FEATURES) {
    const text = features[feature]
    if (text) facts.push([feature, text])
  }
  return facts
}
