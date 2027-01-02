import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import type { Sentence, TextDocument } from '@/api/types'
import { SegmentedControl } from '@/components/ui/SegmentedControl'
import { Legend } from './Legend'
import styles from './Reader.module.css'
import { SentenceList } from './SentenceList'
import { SentenceText } from './SentenceText'
import { TokenCard } from './TokenCard'
import { LENSES, markingOf } from './lenses'
import type { Structure } from './structures'
import { useReader } from './useReader'
import { useUncovered } from './useUncovered'

interface Props {
  document: TextDocument
  /** A sentence to begin by showing the structure of */
  initialSentence?: Sentence
  /** How to show the structure of sentences until the user has chosen otherwise */
  initialStructure?: Structure
  /** Above and below the text */
  header?: ReactNode
  footer?: ReactNode
  /** Beside the text, below the card for the selected word */
  aside: ReactNode
}

/** A text to read, look at through different lenses, and click on for the grammar of each word */
export function Reader({
  document,
  initialSentence,
  initialStructure,
  header,
  footer,
  aside,
}: Props) {
  const [state, { setLens, toggleSolo, select, deselect, toggleDiagram, reveal }] =
    useReader(initialSentence)
  const { lens, solo, selected } = state
  const marking = markingOf(lens)
  const view = { marking, solo, selected, onSelect: select }

  const panel = useRef<HTMLElement>(null)
  const card = useRef<HTMLDivElement>(null)
  useUncovered(card, selected)
  useEffect(() => {
    if (!selected) return
    panel.current?.scrollTo(0, 0)
    const onKeyDown = (e: KeyboardEvent) => e.key === 'Escape' && deselect()
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [selected, deselect])

  return (
    <div className={styles.reader}>
      <div>
        {header}
        <div className={styles.lenses}>
          <SegmentedControl label="Linsur" segments={LENSES} value={lens} onChange={setLens} />
          {marking && (
            <Legend document={document} marking={marking} solo={solo} onToggle={toggleSolo} />
          )}
        </div>
        {lens === 'sentences' ? (
          <SentenceList
            document={document}
            view={view}
            open={state.open}
            revealed={state.revealed}
            initialStructure={initialStructure}
            onToggle={toggleDiagram}
          />
        ) : (
          <div className={styles.text}>
            {document.paragraphs.map((sentences, i) => (
              <p key={i}>
                {sentences.map((sentence, j) => (
                  <SentenceText key={j} sentence={sentence} view={view} />
                ))}
              </p>
            ))}
          </div>
        )}
        {footer}
      </div>
      <aside ref={panel} className={styles.panel} aria-live="polite">
        {selected && (
          <div ref={card} className={styles.card}>
            <TokenCard
              position={selected}
              onClose={deselect}
              onShowSentence={lens === 'sentences' ? undefined : reveal}
            />
          </div>
        )}
        {aside}
      </aside>
    </div>
  )
}
