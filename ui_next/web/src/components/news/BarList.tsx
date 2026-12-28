import { Link } from 'react-router'
import type { NameCount, NameKind } from '@/api/types'
import { namePath } from '@/routes'
import styles from './BarList.module.css'

/** Names with bars that show how often they occur. The most common one comes first. */
export function BarList({ kind, items }: { kind: NameKind; items: NameCount[] }) {
  const most = items[0]?.count ?? 1
  return (
    <ol className={styles.list}>
      {items.map(({ name, count }) => (
        <li key={name}>
          <Link to={namePath(kind, name)}>
            <span>{name}</span>
            <b>{count}</b>
            <i style={{ width: `${(100 * count) / most}%` }} />
          </Link>
        </li>
      ))}
    </ol>
  )
}
