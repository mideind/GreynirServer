import { describe, expect, it } from 'vitest'
import type { Inflection, InflectionTable, Phrase, Sentence, Token } from '@/api/types'
import { placePhrases } from './diagram'
import { explain } from './explain'
import { comparedForms, findOwnForm, taggedWord } from './inflection'
import { looksLikeQuestion } from './question'
import { parseTerminal } from './terminal'
import {
  caseOf,
  describeToken,
  featuresOf,
  highlightOf,
  namesIn,
  wordClassName,
  wordClassOf,
  writtenLemma,
} from './token'
import { phraseInfo } from './vocabulary'

const word = (
  text: string,
  terminal: string,
  lemma: string,
  category: string,
  tag = '',
): Token => ({
  text,
  kind: 'WORD',
  terminal,
  word: { lemma, category, tag },
})
const phrase = (
  tag: string,
  first: number,
  last: number,
  children: Phrase['children'],
): Phrase => ({
  tag,
  name: tag,
  first,
  last,
  children,
})

// Hesturinn beit gras í haganum
const sentence: Sentence = {
  tokens: [
    word('Hesturinn', 'no_et_gr_kk_nf', 'hestur', 'kk', 'NFETgr'),
    word('beit', 'so_1_þf_et_p3_þt_gm_fh', 'bíta', 'so', 'GM-FH-ÞT-3P-ET'),
    word('gras', 'no_et_hk_þf', 'gras', 'hk', 'ÞFET'),
    word('í', 'fs_þgf', 'í', 'fs'),
    word('haganum', 'no_et_gr_kk_þgf', 'hagi', 'kk', 'ÞGFETgr'),
  ],
  tree: phrase('S-MAIN', 0, 4, [
    phrase('IP', 0, 4, [
      phrase('NP-SUBJ', 0, 0, [0]),
      phrase('VP', 1, 4, [
        phrase('VP', 1, 1, [1]),
        phrase('NP-OBJ', 2, 2, [2]),
        phrase('PP', 3, 4, [3, phrase('NP', 4, 4, [4])]),
      ]),
    ]),
  ]),
}
const [hesturinn, beit, , preposition] = sentence.tokens as [Token, Token, Token, Token, Token]

describe('terminals', () => {
  it("separates a verb's own features from the cases it governs", () => {
    expect(parseTerminal(beit)).toEqual({
      category: 'so',
      variants: ['et', 'p3', 'þt', 'gm', 'fh'],
      governs: ['þf'],
    })
  })
  it('reads literal terminals', () => {
    const vera = word('er', "'vera:so'_et_p3", 'vera', 'so')
    expect(parseTerminal(vera)).toMatchObject({ category: 'so', variants: ['et', 'p3'] })
  })
  it('copes with tokens that have none', () => {
    expect(parseTerminal({ text: 'orð', kind: 'WORD' }).category).toBe('')
  })
})

describe('tokens', () => {
  it('knows classes and cases', () => {
    expect(sentence.tokens.map(wordClassOf)).toEqual([
      'noun',
      'verb',
      'noun',
      'preposition',
      'noun',
    ])
    expect(sentence.tokens.map(caseOf)).toEqual(['nf', null, 'þf', null, 'þgf'])
  })
  it('gives words in unparsed sentences no class', () => {
    const token: Token = { text: 'verkinu', kind: 'WORD' }
    expect(wordClassOf(token)).toBeNull()
    expect(wordClassName(token)).toBe('orð')
  })
  it('lists features in a fixed order', () => {
    expect(describeToken(hesturinn)).toEqual([
      ['Grunnmynd', 'hestur'],
      ['Fall', 'nefnifall'],
      ['Tala', 'eintala'],
      ['Kyn', 'karlkyn'],
      ['Greinir', 'með greini'],
    ])
  })
  it('gives the full name of a person in the nominative', () => {
    const ragnar: Token = { text: 'Ragnars', kind: 'PERSON', value: 'Ragnar Bragason' }
    expect(describeToken(ragnar)).toEqual([['Grunnmynd', 'Ragnar Bragason']])
    expect(describeToken({ ...ragnar, text: 'Ragnar Bragason' })).toEqual([])
  })
  it('does not give prepositions the case that they govern', () => {
    expect(describeToken(preposition)).toEqual([])
  })
  it('spells out amounts', () => {
    const amount: Token = { text: '3 milljarða króna', kind: 'AMOUNT', value: [3e9, 'ISK'] }
    expect(describeToken(amount)).toEqual([['Gildi', '3.000.000.000 ISK']])
    expect(highlightOf(amount)).toBe('number')
  })
})

describe('lemmas', () => {
  const lemma = (text: string, parsed: string) => writtenLemma(word(text, 'no', parsed, 'hk', '-'))

  it("keep the author's hyphens", () => {
    expect(lemma('tarot-spilin', 'tarot-spil')).toBe('tarot-spil')
    expect(lemma('fjármála- og efnahagsráðuneytisins', 'fjármála- og efnahags-ráðuneyti')).toBe(
      'fjármála- og efnahagsráðuneyti',
    )
  })
  it("lose the parser's hyphens", () => {
    expect(lemma('tæknivandræðum', 'tækni-vandræði')).toBe('tæknivandræði')
    expect(lemma('tarot-spilakvöldi', 'tarot-spila-kvöld')).toBe('tarot-spilakvöld')
  })
})

describe('explanations', () => {
  it('finds what governs a case', () => {
    expect(explain(sentence, 0)).toContain('frumlag')
    expect(explain(sentence, 1)).toBe('Sögnin „bíta“ stýrir hér þolfalli.')
    expect(explain(sentence, 2)).toContain('andlag sagnarinnar „bíta“')
    expect(explain(sentence, 3)).toBe('Forsetningin „í“ stýrir hér þágufalli.')
    expect(explain(sentence, 4)).toContain('forsetningin „í“ stýrir því falli')
  })
})

describe('inflection', () => {
  const table = (title: string, number: string, forms: string[]): InflectionTable => ({
    title,
    group: null,
    columns: ['án greinis'],
    rows: ['NF', 'ÞF', 'ÞGF', 'EF'].map((c, i) => ({
      label: c,
      cells: [[{ tag: c + number, form: forms[i] ?? '' }]],
    })),
  })
  const inflection: Inflection = {
    binId: 1,
    pattern: null,
    comparison: null,
    tables: [
      table('Eintala', 'ET', ['fyrirtæki', 'fyrirtæki', 'fyrirtæki', 'fyrirtækis']),
      table('Fleirtala', 'FT', ['fyrirtæki', 'fyrirtæki', 'fyrirtækjum', 'fyrirtækja']),
    ],
  }
  it('singles out one of several forms that are spelled alike', () => {
    const token = word('fyrirtæki', 'no_ft_hk_nf', 'fyrirtæki', 'hk', 'NFFT')
    const own = findOwnForm(inflection, token, 'NFFT')
    expect(own?.table.title).toBe('Fleirtala')
    expect(own?.form).toBe(inflection.tables[1]?.rows[0]?.cells[0]?.[0])
  })
  it('falls back on the number of a noun', () => {
    const token = word('fyrirt.', 'no_ft_hk_nf', 'fyrirtæki', 'hk', '-')
    expect(findOwnForm(inflection, token, '')).toMatchObject({
      table: { title: 'Fleirtala' },
      form: null,
    })
  })
  it('puts together a tag for abbreviations', () => {
    const token = word('kr.', 'no_ft_kvk_þf', 'króna', 'kvk', '-')
    expect(token.word && taggedWord(token, token.word).tag).toBe('ÞFFT')
  })
  it('compares adjectives in the right gender', () => {
    const comparison: InflectionTable = {
      title: 'Stigbreyting',
      group: null,
      columns: ['Karlkyn', 'Kvenkyn'],
      rows: [
        ['góður', 'góð'],
        ['betri', 'betri'],
        ['bestur', 'best'],
      ].map((forms) => ({ label: '', cells: forms.map((form) => [{ tag: '', form }]) })),
    }
    const token = word('góða', 'lo_sb_þf_et_kvk', 'góður', 'lo')
    const adjective = { ...inflection, comparison }
    expect(comparedForms(adjective, featuresOf(token).Kyn)).toEqual(['góð', 'betri', 'best'])
    expect(comparedForms(adjective)).toEqual(['góður', 'betri', 'bestur'])
  })
})

describe('diagram', () => {
  const tree = sentence.tree as Phrase
  const outline = (detail: 'main' | 'all') =>
    placePhrases(tree, detail).map(({ phrase: { tag, first }, depth }) => [tag, first, depth])

  it('shows the main phrases without wrappers', () => {
    expect(outline('main')).toEqual([
      ['NP-SUBJ', 0, 0],
      ['VP', 1, 0],
      ['VP', 1, 1],
      ['NP-OBJ', 2, 1],
      ['PP', 3, 1],
    ])
  })
  it('shows all phrases on request', () => {
    expect(outline('all')).toContainEqual(['NP', 4, 2])
  })
  it('describes specific phrases by their general kind', () => {
    expect(phraseInfo('NP-ADDR')).toBe(phraseInfo('NP'))
    expect(phraseInfo('XYZ').description).toBe('')
  })
})

describe('names in a text', () => {
  it('are in the nominative and listed once', () => {
    const ragnar: Token = { text: 'Ragnars', kind: 'PERSON', value: 'Ragnar Bragason' }
    const year: Token = { text: '1969', kind: 'YEAR' }
    const paragraphs = [[{ tokens: [ragnar, year, ragnar], tree: null }]]
    expect(namesIn({ paragraphs })).toEqual([{ kind: 'person', name: 'Ragnar Bragason' }])
  })
})

describe('questions', () => {
  it.each([
    'Hver er forseti Íslands',
    'hvað er klukkan',
    'Af hverju er himinninn blár?',
    'Er rigning á Akureyri',
    'Reykjavík eða Akureyri?',
  ])('recognizes "%s"', (text) => expect(looksLikeQuestion(text)).toBe(true))
  it.each([
    'hver',
    'hver ',
    'hestur',
    'forseti Íslands',
    'á morgun',
    'Hvergerðingar unnu leikinn',
    '',
  ])('does not take "%s" for one', (text) => expect(looksLikeQuestion(text)).toBe(false))
})
