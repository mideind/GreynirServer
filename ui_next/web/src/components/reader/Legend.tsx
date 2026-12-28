import { useMemo } from 'react'
import type { TextDocument } from '@/api/types'
import { colourStyle } from '@/utils/colourStyle'
import styles from './Legend.module.css'
import type { Marking } from './lenses'
import markStyles from './mark.module.css'

interface Props {
  document: TextDocument
  marking: Marking
  /** The category that has been singled out */
  solo: string | null
  onToggle: (category: string) => void
}

/** The categories that occur in a text, and how often. A click singles one out. */
export function Legend({ document, marking, solo, onToggle }: Props) {
  const counts = useMemo(() => {
    const tokens = document.paragraphs.flat().flatMap((sentence) => sentence.tokens)
    const found = new Map<string, number>()
    for (const token of tokens) {
      const key = marking.classify(token)
      if (key) found.set(key, (found.get(key) ?? 0) + 1)
    }
    return found
  }, [document, marking])

  return (
    <div className={styles.legend}>
      {marking.categories.map(
        ([key, { label, colour, line }]) =>
          counts.has(key) && (
            <button
              key={key}
              type="button"
              style={colourStyle(colour)}
              aria-pressed={solo === key}
              onClick={() => onToggle(key)}
            >
              <span className={markStyles.mark} data-line={line}>
                {label}
              </span>
              <small>{counts.get(key)}</small>
            </button>
          ),
      )}
    </div>
  )
}
