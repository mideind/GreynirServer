import styles from './SegmentedControl.module.css'

export interface Segment<T extends string> {
  value: T
  label: string
}

interface Props<T extends string> {
  label: string
  segments: readonly Segment<T>[]
  value: T
  onChange: (value: T) => void
  small?: boolean
}

/** A row of buttons of which exactly one is pressed */
export function SegmentedControl<T extends string>({
  label,
  segments,
  value,
  onChange,
  small,
}: Props<T>) {
  return (
    <div className={styles.control} role="toolbar" aria-label={label} data-small={small}>
      {segments.map((segment) => (
        <button
          key={segment.value}
          type="button"
          aria-pressed={segment.value === value}
          onClick={() => onChange(segment.value)}
        >
          {segment.label}
        </button>
      ))}
    </div>
  )
}
