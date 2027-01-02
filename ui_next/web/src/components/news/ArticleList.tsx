import type { ArticleSummary } from '@/api/types'
import { formatDay } from '@/utils/format'
import { ArticleItem } from './ArticleItem'
import styles from './ArticleList.module.css'

interface Props {
  title: string
  articles: ArticleSummary[]
  /** Whether the articles are from different days */
  showDay?: boolean
}

export function ArticleList({ title, articles, showDay = false }: Props) {
  return (
    <section>
      <h2 className={styles.title}>{title}</h2>
      {articles.map((article) => (
        <ArticleItem key={article.id} article={article} showDay={showDay} />
      ))}
      {!articles.length && <EmptyList>Engar fréttir síðasta árið.</EmptyList>}
    </section>
  )
}

/** Articles under a heading for each day. They must be in order of time. */
export function ArticlesByDay({ articles }: { articles: ArticleSummary[] }) {
  const days = Map.groupBy(articles, (article) => formatDay(article.published))
  return [...days].map(([day, ofDay]) => <ArticleList key={day} title={day} articles={ofDay} />)
}

export function EmptyList({ children }: { children: string }) {
  return <p className={styles.empty}>{children}</p>
}
