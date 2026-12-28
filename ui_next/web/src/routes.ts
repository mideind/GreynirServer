/* The addresses of the application's pages. They are in Icelandic, like the site. */
import type { FeedQuery, NameKind, SearchTarget } from '@/api/types'

const NAME_SLUGS: Record<NameKind, string> = { person: 'folk', place: 'stadur', entity: 'heiti' }

const FEED_PARAMS = {
  topic: 'efni',
  source: 'midill',
  name: 'nafn',
  before: 'fyrir',
} satisfies Record<keyof FeedQuery, string>

/** Route patterns. Names and words are splats since they may contain slashes. */
export const ROUTES = {
  feed: '/',
  article: '/frett/:id',
  overview: '/hverjir-og-hvar',
  person: `/${NAME_SLUGS.person}/*`,
  place: `/${NAME_SLUGS.place}/*`,
  entity: `/${NAME_SLUGS.entity}/*`,
  word: '/ord/:category/*',
  grammar: '/malfraedi',
  answer: '/spurning',
}

export function feedPath(query: FeedQuery = {}): string {
  const params = new URLSearchParams()
  for (const [key, param] of Object.entries(FEED_PARAMS)) {
    const value = query[key as keyof FeedQuery]
    if (value) params.set(param, value)
  }
  const search = params.toString()
  return ROUTES.feed + (search && '?' + search)
}

export function feedQueryFrom(params: URLSearchParams): FeedQuery {
  return {
    topic: params.get(FEED_PARAMS.topic) ?? undefined,
    source: params.get(FEED_PARAMS.source) ?? undefined,
    name: params.get(FEED_PARAMS.name) ?? undefined,
    before: params.get(FEED_PARAMS.before) ?? undefined,
  }
}

export const articlePath = (id: string) => '/frett/' + id

export const namePath = (kind: NameKind, name: string) =>
  `/${NAME_SLUGS[kind]}/${encodeURIComponent(name)}`

/** BÍN's id singles out one of several words that are spelled alike */
export const wordPath = (category: string, lemma: string, binId?: number | null) =>
  `/ord/${category}/${encodeURIComponent(lemma)}` + (binId ? '?bin=' + binId : '')

export const questionFrom = (params: URLSearchParams) => params.get('q')?.trim() ?? ''

export const answerPath = (question: string) =>
  ROUTES.answer + '?' + new URLSearchParams({ q: question }).toString()

/** Goes with a link to an answer when the user has asked for it. Without it, as when the
    address was shared, the page waits for the user to press a button. */
export const ASKED = { asked: true }

export const isAsked = (state: unknown) =>
  typeof state === 'object' && state !== null && 'asked' in state && state.asked === true

export const quizPath = ROUTES.grammar + '#aefa'

export function targetPath(target: SearchTarget): string {
  switch (target.type) {
    case 'article':
      return articlePath(target.id)
    case 'name':
      return namePath(target.kind, target.name)
    case 'word':
      return wordPath(target.category, target.lemma)
  }
}
