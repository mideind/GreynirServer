import type { ReactNode } from 'react'
import { Muted } from './Muted'
import styles from './Section.module.css'

interface Props {
  title: ReactNode
  subtitle?: ReactNode
  /** On a tinted background, to set it apart from the sections around it */
  tinted?: boolean
  children: ReactNode
}

export function Section({ title, subtitle, tinted, children }: Props) {
  return (
    <section className={tinted ? styles.tinted : undefined}>
      <h2 className={styles.title}>{title}</h2>
      {subtitle && <Muted>{subtitle}</Muted>}
      {children}
    </section>
  )
}
