import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { Button } from './Button'
import styles from './FullScreen.module.css'

interface Props {
  /** Said above the content, on one line */
  title: string
  onClose: () => void
  children: ReactNode
}

/** Something that needs all the room there is. Escape closes it, like the button. */
export function FullScreen({ title, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])
  return (
    <dialog
      ref={ref}
      className={styles.dialog}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
    >
      <div className={styles.header}>
        <p title={title}>{title}</p>
        <Button onClick={onClose}>Loka</Button>
      </div>
      <div className={styles.content}>{children}</div>
    </dialog>
  )
}
