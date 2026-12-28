import { useMemo, useState } from 'react'
import type { Phrase, Token } from '@/api/types'
import { SegmentedControl } from '@/components/ui/SegmentedControl'
import { placePhrases } from '@/grammar/diagram'
import type { Detail } from '@/grammar/diagram'
import { isPunctuation, wordClassName } from '@/grammar/token'
import { phraseInfo } from '@/grammar/vocabulary'
import { colourStyle } from '@/utils/colourStyle'
import styles from './SentenceDiagram.module.css'

const DETAILS: { value: Detail; label: string }[] = [
  { value: 'main', label: 'Meginliðir' },
  { value: 'all', label: 'Allir liðir' },
]

interface Props {
  tokens: Token[]
  tree: Phrase
  onSelect?: (index: number) => void
}

/** The structure of a sentence: columns are words, and bars above them are phrases */
export function SentenceDiagram({ tokens, tree, onSelect }: Props) {
  const [detail, setDetail] = useState<Detail>('main')
  const [chosen, setChosen] = useState<Phrase | null>(null)
  const [hovered, setHovered] = useState<Phrase | null>(null)

  const placed = useMemo(() => placePhrases(tree, detail), [tree, detail])
  const wordRow = Math.max(0, ...placed.map(({ depth }) => depth + 1)) + 1
  const lit = hovered ?? chosen

  return (
    <div className={styles.diagram}>
      <SegmentedControl
        small
        label="Nákvæmni"
        segments={DETAILS}
        value={detail}
        onChange={(value) => {
          setDetail(value)
          setChosen(null)
        }}
      />
      {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- lets the keyboard scroll */}
      <div className={styles.scroll} tabIndex={0} role="group" aria-label="Bygging setningarinnar">
        <div
          className={styles.grid}
          style={{ gridTemplateColumns: `repeat(${tokens.length}, max-content)` }}
        >
          {placed.map(({ phrase, depth }, i) => (
            <button
              key={i}
              type="button"
              className={styles.phrase}
              title={phrase.name}
              aria-pressed={phrase === chosen}
              style={{
                ...colourStyle(phraseInfo(phrase.tag).colour),
                gridRow: depth + 1,
                gridColumn: `${phrase.first + 1} / ${phrase.last + 2}`,
              }}
              onMouseEnter={() => setHovered(phrase)}
              onMouseLeave={() => setHovered(null)}
              onClick={() => setChosen(phrase)}
            >
              <span>{phrase.name}</span>
            </button>
          ))}
          {tokens.map((token, i) => (
            <button
              key={i}
              type="button"
              className={styles.word}
              data-lit={!!lit && i >= lit.first && i <= lit.last}
              style={{ gridRow: wordRow, gridColumn: i + 1 }}
              onClick={() => onSelect?.(i)}
            >
              {token.text}
              <small>{isPunctuation(token) ? ' ' : wordClassName(token)}</small>
            </button>
          ))}
        </div>
      </div>
      <p className={styles.caption} aria-live="polite">
        {chosen ? (
          <>
            <b>{chosen.name}.</b> {phraseInfo(chosen.tag).description}
          </>
        ) : (
          'Smelltu á lið til að sjá hvað hann gerir, eða á orð til að skoða það nánar.'
        )}
      </p>
    </div>
  )
}
