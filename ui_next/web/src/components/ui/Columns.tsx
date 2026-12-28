import type { ReactNode } from 'react'
import styles from './Columns.module.css'

interface Props {
  /** The second column can be a sidebar, wide or narrow, or as wide as the first */
  second: 'narrow' | 'wide' | 'equal'
  children: ReactNode
}

/** Two columns, one above the other on small screens. The children are Column elements. */
export function Columns({ second, children }: Props) {
  return (
    <div className={styles.columns} data-second={second}>
      {children}
    </div>
  )
}

/** A column of sections with even space between them */
export function Column({
  as: Element = 'div',
  children,
}: {
  as?: 'div' | 'aside'
  children: ReactNode
}) {
  return <Element className={styles.column}>{children}</Element>
}
