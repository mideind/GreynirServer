import { useSuspenseQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { articleQuery } from '@/api/queries'
import type { Article, NameKind } from '@/api/types'
import { LinkList } from '@/components/news/LinkList'
import { nameItem } from '@/components/news/linkItems'
import { SourceIcon } from '@/components/news/SourceIcon'
import { Reader } from '@/components/reader/Reader'
import { Muted } from '@/components/ui/Muted'
import { PageTitle } from '@/components/ui/PageHeading'
import { Section } from '@/components/ui/Section'
import { articlePath, feedPath } from '@/routes'
import { formatDay, formatTime } from '@/utils/format'
import styles from './ArticlePage.module.css'

export function ArticlePage() {
  const { id = '' } = useParams()
  const { data: article } = useSuspenseQuery(articleQuery(id))
  return (
    <>
      <PageTitle>{article.heading}</PageTitle>
      <Reader
        document={article}
        header={<ArticleHeader article={article} />}
        footer={<ParsingNote article={article} />}
        aside={<ArticleAside article={article} />}
      />
    </>
  )
}

function ArticleHeader({ article }: { article: Article }) {
  const { heading, author, url, source, published, topics } = article
  const hasAuthor = author && !author.startsWith('Ritstjórn')
  return (
    <header className={styles.header}>
      <p className={styles.origin}>
        <SourceIcon domain={source.domain} />
        <Link to={feedPath({ source: source.domain })}>{source.name}</Link>
        <time dateTime={published}>
          {formatDay(published)} kl. {formatTime(published)}
        </time>
        {topics.map(({ id, label }) => (
          <Link key={id} to={feedPath({ topic: id })}>
            {label}
          </Link>
        ))}
      </p>
      <h1>{heading}</h1>
      <p className={styles.author}>
        {hasAuthor && author + '. '}
        <a href={url} rel="noopener noreferrer" target="_blank">
          Opna upprunalegu fréttina á {source.domain}
        </a>
      </p>
    </header>
  )
}

function ParsingNote({ article }: { article: Article }) {
  const sentences = article.paragraphs.flat()
  const parsed = sentences.filter((sentence) => sentence.tree)
  return (
    <p className={styles.note}>
      Greynir gat greint {parsed.length} af {sentences.length} setningum. Smelltu á hvaða orð sem er
      til að sjá hvað býr að baki því.
    </p>
  )
}

const MAX_NAMES = 12

function ArticleAside({ article }: { article: Article }) {
  const { summary, people, places, entities, similar } = article
  const groups: { title: string; kind: NameKind; names: string[] }[] = [
    { title: 'Fólk', kind: 'person', names: people },
    { title: 'Staðir', kind: 'place', names: places },
    { title: 'Önnur heiti', kind: 'entity', names: entities },
  ]
  const mentioned = groups.filter(({ names }) => names.length)
  return (
    <>
      {summary && (
        <Section title="Í stuttu máli">
          <p className={styles.summary}>{summary}</p>
          <Muted>Vélræn samantekt</Muted>
        </Section>
      )}
      {mentioned.length > 0 && (
        <Section title="Koma við sögu">
          {mentioned.map(({ title, kind, names }) => (
            <div key={kind} className={styles.names}>
              <h3>{title}</h3>
              <LinkList items={names.slice(0, MAX_NAMES).map((name) => nameItem({ kind, name }))} />
            </div>
          ))}
        </Section>
      )}
      {similar.length > 0 && (
        <Section title="Svipaðar fréttir">
          <ul className={styles.similar}>
            {similar.map(({ id, heading, source, published }) => (
              <li key={id}>
                <Link to={articlePath(id)}>{heading}</Link>
                <span>
                  {source.name}, {formatDay(published).toLowerCase()}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  )
}
