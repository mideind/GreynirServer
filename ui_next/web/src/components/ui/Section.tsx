import type { ReactNode } from 'react'
import { Muted } from './Muted'
import styles from './Section.module.css'

interface Props {
  title: ReactNode
  subtitle?: ReactNode
  children: ReactNode
}

export function Section({ title, subtitle, children }: Props) {
  return (
    <section>
      <h2 className={styles.title}>{title}</h2>
      {subtitle && <Muted>{subtitle}</Muted>}
      {children}
    </section>
  )
}
