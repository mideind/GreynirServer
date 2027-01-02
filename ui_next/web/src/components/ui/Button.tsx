import type { ComponentProps } from 'react'
import { Link } from 'react-router'
import styles from './Button.module.css'

interface Variant {
  primary?: boolean
}

const className = (primary?: boolean) =>
  primary ? `${styles.button} ${styles.primary}` : styles.button

export function Button({ primary, ...props }: Variant & ComponentProps<'button'>) {
  return <button type="button" className={className(primary)} {...props} />
}

/** A link that looks like a button */
export function ButtonLink({ primary, ...props }: Variant & ComponentProps<typeof Link>) {
  return <Link className={className(primary)} {...props} />
}
