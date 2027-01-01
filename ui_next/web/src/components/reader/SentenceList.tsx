import { useEffect, useRef } from 'react'
import type { Sentence, TextDocument } from '@/api/types'
import { isPunctuation } from '@/grammar/token'
import styles from './SentenceList.module.css'
import { SentenceStructure } from './SentenceStructure'
import { SentenceText } from './SentenceText'
import type { TextView } from './SentenceText'

interface Props {
  document: TextDocument
  view: TextView
  /** Sentences whose diagrams are open */
  open: ReadonlySet<Sentence>
  /** A sentence to scroll to */
  revealed: Sentence | null
  onToggle: (sentence: Sentence) => void
}

/** A text with one sentence on each line, and a diagram of those that parsed */
export function SentenceList({ document, view, open, revealed, onToggle }: Props) {
  const sentences = document.paragraphs.flat().filter((s) => !s.tokens.every(isPunctuation))
  return (
    <div className={styles.list}>
      {sentences.map((sentence, i) => (
        <SentenceRow
          key={i}
          sentence={sentence}
          view={view}
          isOpen={open.has(sentence)}
          isRevealed={sentence === revealed}
          onToggle={() => onToggle(sentence)}
        />
      ))}
    </div>
  )
}

interface RowProps {
  sentence: Sentence
  view: TextView
  isOpen: boolean
  isRevealed: boolean
  onToggle: () => void
}

function SentenceRow({ sentence, view, isOpen, isRevealed, onToggle }: RowProps) {
  const row = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (isRevealed) row.current?.scrollIntoView({ block: 'center' })
  }, [isRevealed])

  return (
    <div ref={row} className={styles.row}>
      <div>
        <p>
          <SentenceText sentence={sentence} view={view} />
        </p>
        {!sentence.tree && (
          <p className={styles.failure}>
            Greynir fann enga heildstæða greiningu á þessari setningu.
          </p>
        )}
      </div>
      {sentence.tree && (
        <button type="button" className={styles.toggle} aria-expanded={isOpen} onClick={onToggle}>
          {isOpen ? 'Fela byggingu' : 'Sýna byggingu'}
        </button>
      )}
      {sentence.tree && isOpen && (
        <div className={styles.diagram}>
          <SentenceStructure
            sentence={sentence}
            tree={sentence.tree}
            selected={view.selected}
            onSelect={view.onSelect}
          />
        </div>
      )}
    </div>
  )
}
