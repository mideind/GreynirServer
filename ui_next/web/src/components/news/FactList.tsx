import type { ReactNode } from 'react'
import styles from './FactList.module.css'

export interface Fact {
  text: string
  detail?: ReactNode
  /** An address on another website */
  href?: string
}

/** Things that the news say about a name */
export function FactList({ facts }: { facts: Fact[] }) {
  return (
    <ul className={styles.list}>
      {facts.map(({ text, detail, href }) => (
        <li key={text}>
          {href ? (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {text}
            </a>
          ) : (
            text
          )}
          {detail && <span>{detail}</span>}
        </li>
      ))}
    </ul>
  )
}
