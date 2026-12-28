import { useSuspenseQuery } from '@tanstack/react-query'
import { Suspense } from 'react'
import { Link, useSearchParams } from 'react-router'
import { feedQuery, trendingQuery } from '@/api/queries'
import type { FeedQuery } from '@/api/types'
import { ArticlesByDay, EmptyList } from '@/components/news/ArticleList'
import { BarList } from '@/components/news/BarList'
import { FeedFilter } from '@/components/news/FeedFilter'
import { IcelandMap } from '@/components/news/IcelandMap'
import { ButtonLink } from '@/components/ui/Button'
import { Column, Columns } from '@/components/ui/Columns'
import { Loading } from '@/components/ui/Loading'
import { PageTitle } from '@/components/ui/PageHeading'
import { Section } from '@/components/ui/Section'
import { feedPath, feedQueryFrom, namePath, quizPath } from '@/routes'
import styles from './FeedPage.module.css'

export function FeedPage() {
  const [params] = useSearchParams()
  const query = feedQueryFrom(params)
  return (
    <>
      <PageTitle>Fréttir</PageTitle>
      <FeedFilter query={query} />
      <Columns second="narrow">
        <Suspense key={params.toString()} fallback={<Loading>Sæki fréttir …</Loading>}>
          <Feed query={query} />
        </Suspense>
        <Suspense fallback={<Loading />}>
          <Trending />
        </Suspense>
      </Columns>
    </>
  )
}

function Feed({ query }: { query: FeedQuery }) {
  const { data } = useSuspenseQuery(feedQuery(query))
  return (
    <Column>
      <ArticlesByDay articles={data.items} />
      {!data.items.length && (
        <EmptyList>Engar fréttir fundust. Prófaðu að velja annan efnisflokk eða miðil.</EmptyList>
      )}
      {data.next && (
        <div className={styles.older}>
          <ButtonLink to={feedPath({ ...query, before: data.next })}>Eldri fréttir</ButtonLink>
        </div>
      )}
    </Column>
  )
}

const MAX_ABROAD = 7

function Trending() {
  const { data } = useSuspenseQuery(trendingQuery)
  const abroad = data.places.abroad.slice(0, MAX_ABROAD)
  return (
    <Column as="aside">
      <Section title="Oftast í fréttum" subtitle="Fjöldi frétta síðustu tvo daga">
        <BarList kind="person" items={data.people} />
      </Section>
      <Section title="Hvar er það að gerast?" subtitle="Staðir í fréttum síðustu þrjá daga">
        <IcelandMap places={data.places.iceland} />
        <p className={styles.abroad}>
          Erlendis:{' '}
          {abroad.map(({ name }, i) => (
            <span key={name}>
              {i > 0 && ', '}
              <Link to={namePath('place', name)}>{name}</Link>
            </span>
          ))}
        </p>
      </Section>
      <Section title="Í hvaða falli er orðið?" tinted>
        <p className={styles.promotion}>Spreyttu þig á setningum úr fréttum dagsins.</p>
        <ButtonLink to={quizPath}>Æfa föllin</ButtonLink>
      </Section>
    </Column>
  )
}
