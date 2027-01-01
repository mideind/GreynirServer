import { queryOptions } from '@tanstack/react-query'
import { get, post } from './client'
import type {
  Article,
  FeedFilters,
  FeedPage,
  FeedQuery,
  GrammarTree,
  Inflection,
  NameBrief,
  NameKind,
  NameSubject,
  Overview,
  QuestionResult,
  QuizQuestion,
  SearchGroup,
  TextDocument,
  Trending,
  Word,
  WordSubject,
} from './types'

export const feedQuery = ({ topic, source, name, before }: FeedQuery) =>
  queryOptions({
    queryKey: ['feed', { topic, source, name, before }],
    queryFn: ({ signal }) => get<FeedPage>(['feed'], { topic, source, name, before }, signal),
  })

export const feedFiltersQuery = queryOptions({
  queryKey: ['feed-filters'],
  queryFn: () => get<FeedFilters>(['feed', 'filters']),
})

export const trendingQuery = queryOptions({
  queryKey: ['trending'],
  queryFn: () => get<Trending>(['trending']),
})

export const overviewQuery = queryOptions({
  queryKey: ['overview'],
  queryFn: () => get<Overview>(['overview']),
})

export const articleQuery = (id: string) =>
  queryOptions({
    queryKey: ['article', id],
    queryFn: ({ signal }) => get<Article>(['articles', id], {}, signal),
  })

export const nameQuery = (kind: NameKind, name: string) =>
  queryOptions({
    queryKey: ['name', kind, name],
    queryFn: ({ signal }) => get<NameSubject>(['names', kind, name], {}, signal),
  })

export const briefQuery = (kind: NameKind, name: string) =>
  queryOptions({
    queryKey: ['brief', kind, name],
    queryFn: ({ signal }) => get<NameBrief>(['briefs', kind, name], {}, signal),
  })

export const wordQuery = (category: string, lemma: string, binId: string | null) =>
  queryOptions({
    queryKey: ['word', category, lemma, binId],
    queryFn: ({ signal }) => get<WordSubject>(['words', category, lemma], { bin: binId }, signal),
  })

/** The inflection of a word, as it is used in a text */
export const inflectionQuery = ({ category, lemma, tag }: Word, form: string) =>
  queryOptions({
    queryKey: ['inflection', category, lemma, form, tag],
    queryFn: ({ signal }) =>
      get<Inflection>(['inflections', category, lemma], { form, tag }, signal),
  })

export const searchQuery = (text: string) =>
  queryOptions({
    queryKey: ['search', text],
    queryFn: ({ signal }) => get<SearchGroup[]>(['search'], { q: text }, signal),
  })

/** Asking can cost money, so it is never repeated without the user's asking for it */
export const answerQuery = (question: string) =>
  queryOptions({
    queryKey: ['answer', question],
    queryFn: () => post<QuestionResult>(['answers'], { question }),
    staleTime: Infinity,
    gcTime: 60 * 60 * 1000,
    retry: false,
  })

/** Every round is a new question, so rounds must have different numbers */
export const quizQuery = (round: number) =>
  queryOptions({
    queryKey: ['quiz', round],
    queryFn: () => get<QuizQuestion>(['quiz']),
    staleTime: Infinity,
  })

export const MAX_ANALYSIS_LENGTH = 1200

/** The full tree of a sentence, or null if it doesn't parse. This keeps the parser busy for a while. */
export const grammarTreeQuery = (text: string) =>
  queryOptions({
    queryKey: ['tree', text],
    queryFn: () => post<GrammarTree | null>(['trees'], { text }),
    staleTime: Infinity,
    retry: false,
  })

export const analyse = (text: string) => post<TextDocument>(['analysis'], { text })
