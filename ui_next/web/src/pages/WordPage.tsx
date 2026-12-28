import { useSuspenseQuery } from '@tanstack/react-query'
import { useParams, useSearchParams } from 'react-router'
import { wordQuery } from '@/api/queries'
import { ArticleList } from '@/components/news/ArticleList'
import { BarList } from '@/components/news/BarList'
import { WeeklyChart } from '@/components/news/WeeklyChart'
import { Column, Columns } from '@/components/ui/Columns'
import { SubjectHeading } from '@/components/ui/PageHeading'
import { Section } from '@/components/ui/Section'
import { WordCard } from '@/components/word/WordCard'
import { WORD_CATEGORIES, WORD_CLASSES } from '@/grammar/vocabulary'

/** A word from the dictionary, and its use in the news */
export function WordPage() {
  const { category = '', '*': lemma = '' } = useParams()
  const [params] = useSearchParams()
  const { data: word } = useSuspenseQuery(wordQuery(category, lemma, params.get('bin')))
  const { mentions, inflection, categoryName } = word
  const wordClass = WORD_CATEGORIES[category]?.wordClass ?? 'other'
  return (
    <>
      <SubjectHeading title={`${word.lemma} í fréttum`} />
      <Columns second="wide">
        <Column>
          <WeeklyChart total={mentions.total} weeks={mentions.weeks} />
          <ArticleList title="Nýjustu fréttir" articles={mentions.articles} showDay />
        </Column>
        <Column as="aside">
          <WordCard
            word={word.lemma}
            wordClass={{ name: categoryName, colour: WORD_CLASSES[wordClass].colour }}
            inflection={inflection}
          />
          {mentions.related.length > 0 && (
            <Section title="Oft nefnd í sömu fréttum" subtitle="Fjöldi sameiginlegra frétta">
              <BarList kind="person" items={mentions.related} />
            </Section>
          )}
        </Column>
      </Columns>
    </>
  )
}
