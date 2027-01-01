/* The words we use for grammar, and how each category looks on the page */
import type { Case, NameKind, TokenKind } from '@/api/types'

/* The colours carry meaning, as they always have in Greynir: things are blue
   (nouns, and in a lighter blue the pronouns that stand in for them), actions
   are red (verbs), descriptions green (adjectives), and the words that join
   others together amber. Phrases take the colour of the word they are built
   around, so noun phrases are blue and verb phrases red. */
export type Colour =
  | 'var(--blue-mark)'
  | 'var(--red-mark)'
  | 'var(--green-mark)'
  | 'var(--cyan-mark)'
  | 'var(--amber-mark)'
  | 'var(--purple-mark)'
  | 'var(--grey-mark)'
  | 'var(--ink)'

const BLUE = 'var(--blue-mark)'
const RED = 'var(--red-mark)'
const GREEN = 'var(--green-mark)'
const CYAN = 'var(--cyan-mark)'
const AMBER = 'var(--amber-mark)'
const PURPLE = 'var(--purple-mark)'
const GREY = 'var(--grey-mark)'
/** The colour of plain text. Grey letters would look as if they were switched off. */
const INK = 'var(--ink)'

export interface Category {
  label: string
  colour: Colour
}

/* ---- Word classes ---- */

export type WordClass =
  'noun' | 'verb' | 'adjective' | 'pronoun' | 'preposition' | 'adverb' | 'conjunction' | 'other'

export const WORD_CLASSES: Record<WordClass, Category> = {
  noun: { label: 'Nafnorð', colour: BLUE },
  verb: { label: 'Sagnorð', colour: RED },
  adjective: { label: 'Lýsingarorð', colour: GREEN },
  pronoun: { label: 'Fornöfn', colour: CYAN },
  preposition: { label: 'Forsetningar', colour: AMBER },
  adverb: { label: 'Atviksorð', colour: PURPLE },
  conjunction: { label: 'Samtengingar', colour: AMBER },
  other: { label: 'Önnur orð', colour: INK },
}

/** Categories in terminals and in BÍN: the class that each belongs to, and its name */
export const WORD_CATEGORIES: Partial<Record<string, { wordClass: WordClass; name: string }>> = {
  no: { wordClass: 'noun', name: 'nafnorð' },
  kk: { wordClass: 'noun', name: 'nafnorð' },
  kvk: { wordClass: 'noun', name: 'nafnorð' },
  hk: { wordClass: 'noun', name: 'nafnorð' },
  person: { wordClass: 'noun', name: 'mannsnafn' },
  entity: { wordClass: 'noun', name: 'sérnafn' },
  sérnafn: { wordClass: 'noun', name: 'sérnafn' },
  fyrirtæki: { wordClass: 'noun', name: 'fyrirtæki' },
  company: { wordClass: 'noun', name: 'fyrirtæki' },
  gata: { wordClass: 'noun', name: 'götuheiti' },
  so: { wordClass: 'verb', name: 'sagnorð' },
  lo: { wordClass: 'adjective', name: 'lýsingarorð' },
  fn: { wordClass: 'pronoun', name: 'fornafn' },
  pfn: { wordClass: 'pronoun', name: 'persónufornafn' },
  abfn: { wordClass: 'pronoun', name: 'afturbeygt fornafn' },
  fs: { wordClass: 'preposition', name: 'forsetning' },
  ao: { wordClass: 'adverb', name: 'atviksorð' },
  eo: { wordClass: 'adverb', name: 'atviksorð' },
  tao: { wordClass: 'adverb', name: 'atviksorð' },
  spao: { wordClass: 'adverb', name: 'spurnaratviksorð' },
  st: { wordClass: 'conjunction', name: 'samtenging' },
  stt: { wordClass: 'conjunction', name: 'samtenging' },
  gr: { wordClass: 'other', name: 'greinir' },
  nhm: { wordClass: 'other', name: 'nafnháttarmerki' },
  to: { wordClass: 'other', name: 'töluorð' },
  töl: { wordClass: 'other', name: 'töluorð' },
  tala: { wordClass: 'other', name: 'tala' },
  uh: { wordClass: 'other', name: 'upphrópun' },
}

export const TOKEN_KIND_NAMES: Partial<Record<TokenKind, string>> = {
  PUNCTUATION: 'greinarmerki',
  TIME: 'tímasetning',
  DATE: 'dagsetning',
  YEAR: 'ártal',
  NUMBER: 'tala',
  TELNO: 'símanúmer',
  PERCENT: 'hlutfall',
  URL: 'vefslóð',
  ORDINAL: 'raðtala',
  TIMESTAMP: 'tímapunktur',
  CURRENCY: 'gjaldmiðill',
  AMOUNT: 'upphæð',
  PERSON: 'mannsnafn',
  EMAIL: 'netfang',
  ENTITY: 'sérnafn',
  UNKNOWN: 'óþekkt orð',
  DATEABS: 'dagsetning',
  DATEREL: 'dagsetning',
  TIMESTAMPABS: 'tímapunktur',
  TIMESTAMPREL: 'tímapunktur',
  MEASUREMENT: 'mæling',
  NUMWLETTER: 'tala',
  DOMAIN: 'lén',
  HASHTAG: 'myllumerki',
  MOLECULE: 'sameind',
  SSN: 'kennitala',
  USERNAME: 'notandanafn',
  SERIALNUMBER: 'raðnúmer',
  COMPANY: 'fyrirtæki',
}

/* ---- Cases ---- */

export interface CaseInfo extends Category {
  /** The name in the dative, as in "stendur í þolfalli" */
  dative: string
  /** The word that schoolchildren put in front of a noun to find its case */
  cue: string
}

export const CASES: Record<Case, CaseInfo> = {
  nf: { label: 'Nefnifall', colour: BLUE, dative: 'nefnifalli', cue: 'hér er' },
  þf: { label: 'Þolfall', colour: AMBER, dative: 'þolfalli', cue: 'um' },
  þgf: { label: 'Þágufall', colour: GREEN, dative: 'þágufalli', cue: 'frá' },
  ef: { label: 'Eignarfall', colour: PURPLE, dative: 'eignarfalli', cue: 'til' },
}

export const CASE_ORDER: Case[] = ['nf', 'þf', 'þgf', 'ef']

export const isCase = (s: string): s is Case => Object.hasOwn(CASES, s)

/* ---- Names and numbers ---- */

export type Highlight = NameKind | 'number'

export const HIGHLIGHTS: Record<Highlight, Category> = {
  person: { label: 'Fólk', colour: BLUE },
  place: { label: 'Staðir', colour: AMBER },
  entity: { label: 'Önnur heiti', colour: CYAN },
  number: { label: 'Tölur og tími', colour: GREEN },
}

/* ---- Grammatical features ---- */

/** In the order that they are listed in */
export const FEATURES = [
  'Fall',
  'Tala',
  'Kyn',
  'Greinir',
  'Persóna',
  'Tíð',
  'Háttur',
  'Mynd',
  'Stig',
  'Beyging',
] as const

export type Feature = (typeof FEATURES)[number]

/** What the variants in terminals say, e.g. in no_et_nf_kk */
export const VARIANTS: Partial<Record<string, readonly [Feature, string]>> = {
  nf: ['Fall', 'nefnifall'],
  þf: ['Fall', 'þolfall'],
  þgf: ['Fall', 'þágufall'],
  ef: ['Fall', 'eignarfall'],
  et: ['Tala', 'eintala'],
  ft: ['Tala', 'fleirtala'],
  kk: ['Kyn', 'karlkyn'],
  kvk: ['Kyn', 'kvenkyn'],
  hk: ['Kyn', 'hvorugkyn'],
  p1: ['Persóna', 'fyrsta'],
  p2: ['Persóna', 'önnur'],
  p3: ['Persóna', 'þriðja'],
  nt: ['Tíð', 'nútíð'],
  þt: ['Tíð', 'þátíð'],
  gm: ['Mynd', 'germynd'],
  mm: ['Mynd', 'miðmynd'],
  fh: ['Háttur', 'framsöguháttur'],
  vh: ['Háttur', 'viðtengingarháttur'],
  nh: ['Háttur', 'nafnháttur'],
  bh: ['Háttur', 'boðháttur'],
  lhnt: ['Háttur', 'lýsingarháttur nútíðar'],
  lhþt: ['Háttur', 'lýsingarháttur þátíðar'],
  sagnb: ['Háttur', 'sagnbót'],
  gr: ['Greinir', 'með greini'],
  sb: ['Beyging', 'sterk'],
  vb: ['Beyging', 'veik'],
  mst: ['Stig', 'miðstig'],
  esb: ['Stig', 'efsta stig'],
  evb: ['Stig', 'efsta stig'],
}

/* ---- Phrases ---- */

export interface PhraseInfo {
  colour: Colour
  description: string
}

const PHRASES: Partial<Record<string, PhraseInfo>> = {
  'NP-SUBJ': {
    colour: BLUE,
    description:
      'Frumlagið segir hver eða hvað gerir það sem sögnin lýsir. Það er oftast í nefnifalli.',
  },
  'NP-OBJ': {
    colour: BLUE,
    description: 'Beint andlag er það sem sögnin beinist að. Sögnin ræður fallinu.',
  },
  'NP-IOBJ': {
    colour: BLUE,
    description: 'Óbeint andlag er sá sem fær eða nýtur, oftast í þágufalli.',
  },
  'NP-PRD': {
    colour: BLUE,
    description:
      'Sagnfylling segir hvað frumlagið er eða verður, til dæmis á eftir sögninni „vera“.',
  },
  'NP-POSS': {
    colour: BLUE,
    description: 'Eignarfallsliður segir hver á eða hverju eitthvað tilheyrir.',
  },
  NP: {
    colour: BLUE,
    description: 'Nafnliður er nafnorð eða fornafn ásamt þeim orðum sem fylgja því.',
  },
  VP: { colour: RED, description: 'Sagnliður er sögnin ásamt því sem henni fylgir.' },
  'VP-AUX': {
    colour: RED,
    description: 'Hjálparsögn stendur með aðalsögninni og ræður tíð og hætti.',
  },
  PP: {
    colour: AMBER,
    description: 'Forsetningarliður er forsetning og nafnliðurinn sem hún stýrir falli á.',
  },
  ADVP: { colour: PURPLE, description: 'Atviksliður segir hvernig, hvar eða hvenær.' },
  ADJP: { colour: GREEN, description: 'Lýsingarliður lýsir nafnorði nánar.' },
  'CP-REL': {
    colour: GREY,
    description:
      'Tilvísunarsetning er aukasetning sem lýsir orðinu á undan. Hún hefst oftast á „sem“.',
  },
  'CP-THT': {
    colour: GREY,
    description: 'Skýringarsetning er aukasetning sem hefst oftast á „að“.',
  },
  'IP-INF': {
    colour: RED,
    description: 'Nafnháttarsetning er byggð utan um sögn í nafnhætti.',
  },
  IP: {
    colour: GREY,
    description: 'Beygingarliður er kjarni setningarinnar: frumlagið og það sem um það er sagt.',
  },
  CP: {
    colour: GREY,
    description: 'Aukasetning stendur ekki ein heldur er hluti af stærri setningu.',
  },
  S: { colour: GREY, description: 'Heil setning eða málsgrein.' },
}

/** Tags get more specific from left to right, so NP-ADDR is described as an NP */
export function phraseInfo(tag: string): PhraseInfo {
  for (let t = tag; t; t = t.slice(0, Math.max(0, t.lastIndexOf('-')))) {
    const info = PHRASES[t]
    if (info) return info
  }
  return { colour: GREY, description: '' }
}
