import type { ReactNode } from 'react'
import styles from './FactList.module.css'

export interface Fact {
  text: string
  detail?: ReactNode
}

/** Things that the news say about a name */
export function FactList({ facts }: { facts: Fact[] }) {
  return (
    <ul className={styles.list}>
      {facts.map(({ text, detail }) => (
        <li key={text}>
          {text}
          {detail && <span>{detail}</span>}
        </li>
      ))}
    </ul>
  )
}
