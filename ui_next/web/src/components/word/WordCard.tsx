import type { ReactNode } from 'react'
import type { Inflection } from '@/api/types'
import type { OwnForm } from '@/grammar/inflection'
import type { Colour } from '@/grammar/vocabulary'
import { colourStyle } from '@/utils/colourStyle'
import styles from './WordCard.module.css'
import { WordInflection } from './WordInflection'

interface Props {
  /** The word, as it is in the text or in the dictionary */
  word: string
  wordClass: { name: string; colour: Colour }
  /** What is known about the word, as labels and values */
  details?: [label: string, value: string][]
  /** Why the word looks the way it does in its sentence */
  explanation?: string
  inflection?: Inflection
  /** The form that the word has in its sentence, if it is in one */
  ownForm?: OwnForm | null
  /** The word's gender, if it is an adjective in a sentence */
  gender?: string
  /** Anything else there is to say about the word */
  children?: ReactNode
  /** Buttons that lead further */
  actions?: ReactNode
  onClose?: () => void
}

/**
 * A word and its inflection. This is the one way that words are presented, whether
 * they come from a text or from the dictionary. It only draws what it is given, see
 * TokenCard for the words in a text and WordPage for those from the dictionary.
 */
export function WordCard({
  word,
  wordClass,
  details = [],
  explanation,
  inflection,
  ownForm,
  gender,
  children,
  actions,
  onClose,
}: Props) {
  return (
    <section className={styles.card} aria-label={word}>
      {onClose && (
        <button type="button" className={styles.close} aria-label="Loka" onClick={onClose}>
          ×
        </button>
      )}
      <p className={styles.word}>{word}</p>
      <p className={styles.wordClass} style={colourStyle(wordClass.colour)}>
        {wordClass.name}
      </p>
      {details.length > 0 && (
        <dl className={styles.details}>
          {details.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {explanation && <p className={styles.explanation}>{explanation}</p>}
      {children && <div className={styles.extras}>{children}</div>}
      {inflection && <WordInflection inflection={inflection} own={ownForm} gender={gender} />}
      {actions && <div className={styles.actions}>{actions}</div>}
    </section>
  )
}
