import { Button } from './Button'
import styles from './Retry.module.css'

/** Something went wrong that may well work the next time */
export function Retry({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className={styles.retry}>
      <p>{message}</p>
      <Button onClick={onRetry}>Reyna aftur</Button>
    </div>
  )
}
