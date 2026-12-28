import type { ReactNode } from 'react'
import styles from './PageHeading.module.css'

export function PageTitle({ children }: { children: string }) {
  return <title>{children + ' | Greynir'}</title>
}

/** The heading of a page, which also becomes the title of its browser tab */
export function PageHeading({ children }: { children: string }) {
  return (
    <>
      <PageTitle>{children}</PageTitle>
      <h1 className={styles.heading}>{children}</h1>
    </>
  )
}

/** The large heading of a page about one particular name or word */
export function SubjectHeading({ title, lead }: { title: string; lead?: ReactNode }) {
  return (
    <header className={styles.subject}>
      <PageTitle>{title}</PageTitle>
      <h1>{title}</h1>
      {lead && <p>{lead}</p>}
    </header>
  )
}
