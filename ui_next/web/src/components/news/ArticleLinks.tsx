import { Link } from 'react-router'
import type { ArticleLink } from '@/api/types'
import { articlePath } from '@/routes'
import { formatDay } from '@/utils/format'
import styles from './ArticleLinks.module.css'

/** Headings of articles, with their origin. See ArticleList for articles with excerpts. */
export function ArticleLinks({ articles }: { articles: ArticleLink[] }) {
  return (
    <ul className={styles.list}>
      {articles.map(({ id, heading, source, published }) => (
        <li key={id}>
          <Link to={articlePath(id)}>{heading}</Link>
          <span>
            {source.name}, {formatDay(published).toLowerCase()}
          </span>
        </li>
      ))}
    </ul>
  )
}
