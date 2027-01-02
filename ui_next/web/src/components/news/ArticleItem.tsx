import { Link } from 'react-router'
import type { ArticleSummary } from '@/api/types'
import { articlePath } from '@/routes'
import { formatShortDay, formatTime } from '@/utils/format'
import styles from './ArticleItem.module.css'
import { LinkList } from './LinkList'
import { nameItem } from './linkItems'
import { SourceIcon } from './SourceIcon'

const MAX_NAMES = 4

export function ArticleItem({ article, showDay }: { article: ArticleSummary; showDay: boolean }) {
  const { id, heading, published, source, excerpt, names, also } = article
  return (
    <article className={styles.item}>
      <div className={styles.origin}>
        <SourceIcon domain={source.domain} />
        <span>{source.name}</span>
        <time dateTime={published}>
          {showDay ? formatShortDay(published) : formatTime(published)}
        </time>
      </div>
      <div>
        <h3>
          <Link to={articlePath(id)}>{heading}</Link>
        </h3>
        {excerpt && <p>{excerpt}</p>}
        {names.length > 0 && (
          <LinkList items={names.map((name) => nameItem(name))} limit={MAX_NAMES} />
        )}
        {also.length > 0 && (
          <div className={styles.also}>
            <b>Sama frétt víðar</b>
            <ul>
              {also.map((other) => (
                <li key={other.id}>
                  <Link to={articlePath(other.id)}>{other.heading}</Link>{' '}
                  <span>
                    {other.source.name} {formatTime(other.published)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </article>
  )
}
