import { Link } from 'react-router'
import styles from './LinkList.module.css'
import type { LinkListItem } from './linkItems'

interface Props {
  items: LinkListItem[]
  /** Show no more than this many, and say how many are left */
  limit?: number
  large?: boolean
}

/** Names or words in running lines, each a link to its own page */
export function LinkList({ items, limit = items.length, large }: Props) {
  const rest = items.length - limit
  return (
    <ul className={styles.list} data-large={large}>
      {items.slice(0, limit).map(({ label, to, kind, count }) => (
        <li key={to}>
          <Link to={to} className={styles.link} data-kind={kind}>
            {label}
            {count !== undefined && <small> {count}</small>}
          </Link>
        </li>
      ))}
      {rest > 0 && <li className={styles.rest}>og {rest} til</li>}
    </ul>
  )
}
