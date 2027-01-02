import type { ReactNode } from 'react'
import styles from './Muted.module.css'

/** Small print */
export function Muted({ as: Element = 'p', children }: { as?: 'p' | 'span'; children: ReactNode }) {
  return <Element className={styles.muted}>{children}</Element>
}
