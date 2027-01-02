import styles from './Loading.module.css'

export function Loading({ children = 'Sæki gögn …' }: { children?: string }) {
  return (
    <p className={styles.loading} role="status">
      {children}
    </p>
  )
}
