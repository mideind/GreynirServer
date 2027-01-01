/* The JSON that the Python server returns, see ui_next/backend/api.py */

export type NameKind = 'person' | 'place' | 'entity'

export type Case = 'nf' | 'þf' | 'þgf' | 'ef'

export type TokenKind =
  | 'PUNCTUATION'
  | 'TIME'
  | 'DATE'
  | 'YEAR'
  | 'NUMBER'
  | 'WORD'
  | 'TELNO'
  | 'PERCENT'
  | 'URL'
  | 'ORDINAL'
  | 'TIMESTAMP'
  | 'CURRENCY'
  | 'AMOUNT'
  | 'PERSON'
  | 'EMAIL'
  | 'ENTITY'
  | 'UNKNOWN'
  | 'DATEABS'
  | 'DATEREL'
  | 'TIMESTAMPABS'
  | 'TIMESTAMPREL'
  | 'MEASUREMENT'
  | 'NUMWLETTER'
  | 'DOMAIN'
  | 'HASHTAG'
  | 'MOLECULE'
  | 'SSN'
  | 'USERNAME'
  | 'SERIALNUMBER'
  | 'COMPANY'

export interface Source {
  domain: string
  name: string
}

/** Something that can be chosen from a list, with its label in the grammatical case that fits */
export interface Choice {
  id: string
  label: string
}

/* ---- Texts ---- */

export interface Word {
  /** Compounds that the parser put together itself have hyphens at their joints */
  lemma: string
  /** BÍN's word category, e.g. kk, kvk, hk, so, lo */
  category: string
  /** BÍN's tag for the exact form that the parser settled on, e.g. NFETgr */
  tag: string
}

export interface Token {
  text: string
  kind: TokenKind
  spaceBefore?: true
  /** The grammar terminal that the token matched, e.g. no_et_nf_kk. Absent if the sentence didn't parse. */
  terminal?: string
  word?: Word
  /** The meaning of numbers, amounts and the like. Its form depends on the kind. */
  value?: unknown
  isPlace?: true
  /** The word is distinctive enough to be worth looking up in the news */
  inNews?: true
}

/** A phrase in a sentence tree. Its leaves are indices into the sentence's tokens. */
export interface Phrase {
  tag: string
  name: string
  first: number
  last: number
  children: (Phrase | number)[]
  /** What the parser thought of it. Only in full trees. */
  score?: number
}

export interface Sentence {
  tokens: Token[]
  /** Null if the parser found no complete analysis */
  tree: Phrase | null
}

/** A sentence with its full parse tree, where phrases have the names of the parser's own grammar */
export interface GrammarTree {
  sentence: Sentence
  tree: Phrase
  /** The number of trees that the parser had to choose from */
  combinations: number
}

export interface TextDocument {
  paragraphs: Sentence[][]
}

/* ---- Articles ---- */

export interface ArticleLink {
  id: string
  heading: string
  /** ISO 8601, in UTC */
  published: string
  source: Source
}

export interface NameLink {
  kind: NameKind
  name: string
}

export interface ArticleSummary extends ArticleLink {
  excerpt: string
  names: NameLink[]
  /** Coverage of the same story by other sources */
  also: ArticleLink[]
}

export type Language = 'is' | 'en' | 'pl'

export interface Article extends ArticleLink, TextDocument {
  url: string
  author: string
  topics: Choice[]
  people: string[]
  places: string[]
  entities: string[]
  /** Machine-made summaries, in the languages that there are any in */
  summaries: Partial<Record<Language, string>>
  similar: ArticleLink[]
}

export interface FeedFilters {
  topics: Choice[]
  sources: Choice[]
}

export interface FeedQuery {
  topic?: string
  source?: string
  name?: string
  /** A cursor from FeedPage.next */
  before?: string
}

export interface FeedPage {
  items: ArticleSummary[]
  next: string | null
}

/* ---- People, places, entities and words ---- */

export interface Location {
  lat: number
  lon: number
}

export interface NameCount {
  name: string
  count: number
}

export interface PlaceCount extends NameCount, Location {}

export interface Places {
  iceland: PlaceCount[]
  abroad: NameCount[]
}

export interface WordCount {
  lemma: string
  category: string
  count: number
}

export interface Trending {
  people: NameCount[]
  places: Places
}

export interface Overview extends Trending {
  words: WordCount[]
}

export interface WeekCount {
  start: string
  count: number
}

export interface Mentions {
  total: number
  /** A year, or eight weeks for the most common names and words */
  weeks: WeekCount[]
  articles: ArticleSummary[]
  /** People who are often in the same articles */
  related: NameCount[]
}

export interface Title {
  title: string
  count: number
  last: string
}

export interface Definition {
  verb: string
  definition: string
}

/** A small photo, found by searching the web for a name. It may be of a namesake. */
export interface Photo {
  url: string
  width: number
  height: number
  /** The web page that the photo is from, and the name of its site */
  page: string
  site: string
}

/** The most important things about a name */
export interface NameBrief {
  facts: string[]
  photo: Photo | null
}

export interface NameSubject extends NameLink {
  mentions: Mentions
  photo: Photo | null
  titles: Title[]
  definitions: Definition[]
  location: Location | null
}

export interface WordSubject {
  lemma: string
  category: string
  categoryName: string
  mentions: Mentions
  inflection: Inflection
}

/* ---- Inflection ---- */

export interface InflectedForm {
  /** BÍN's tag. It tells apart forms that are spelled alike. */
  tag: string
  form: string
}

export interface InflectionRow {
  label: string
  /** One cell for each column, with alternative forms side by side */
  cells: InflectedForm[][]
}

export interface InflectionTable {
  title: string
  /** The group that a less common table belongs to */
  group: string | null
  columns: string[]
  rows: InflectionRow[]
}

export interface Inflection {
  binId: number | null
  /** The word in BÍN that a compound was inflected like, if the compound isn't there itself */
  pattern: string | null
  /** How an adjective compares. Its forms are all in the other tables too. */
  comparison: InflectionTable | null
  tables: InflectionTable[]
}

/* ---- Questions ---- */

/** What an answer is based on: the news, one of Greynir's other sources, or a language model.
    Headlines are an answer to the question what the news is. */
export type AnswerOrigin = 'news' | 'headlines' | 'greynir' | 'gpt'

export interface Answer extends TextDocument {
  origin: AnswerOrigin
  /** Where Greynir looked the answer up, if known */
  source: string | null
  text: string
  /** Who or what the answer is about, if it comes from the news */
  name: NameLink | null
  photo: Photo | null
  /** Other answers that have been seen in the news */
  alternatives: { text: string; name: NameLink | null }[]
  /** The news that the answer is from */
  articles: ArticleLink[]
}

export interface QuestionResult {
  /** With capital letters and a question mark where they belong */
  question: string
  answer: Answer | null
}

/* ---- About ---- */

export interface About {
  /** The number of articles that Greynir has analyzed */
  articles: number
  /** The share of recent sentences that it found a tree for */
  parsed: number | null
  sources: string[]
  /** The software that it runs on, with its repository on GitHub */
  versions: { name: string; version: string; repository: string }[]
}

/* ---- Search ---- */

export type SearchTarget =
  | { type: 'article'; id: string }
  | { type: 'name'; kind: NameKind; name: string }
  | { type: 'word'; category: string; lemma: string }

export interface SearchHit {
  label: string
  detail: string
  target: SearchTarget
}

export interface SearchGroup {
  label: string
  hits: SearchHit[]
}
