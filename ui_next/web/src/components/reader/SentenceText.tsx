import { Fragment, memo } from 'react'
import type { Sentence } from '@/api/types'
import { isPunctuation } from '@/grammar/token'
import type { Category } from '@/grammar/vocabulary'
import { colourStyle } from '@/utils/colourStyle'
import marked from '@/components/ui/marked.module.css'
import styles from './SentenceText.module.css'
import type { Marking } from './lenses'
import type { Position } from './useReader'

/** How the words of a text are currently shown */
export interface TextView {
  marking: Marking | null
  solo: string | null
  selected: Position | null
  onSelect: (sentence: Sentence, index: number) => void
}

/** A sentence in which every word can be clicked */
export function SentenceText({ sentence, view }: { sentence: Sentence; view: TextView }) {
  const { marking, solo, selected, onSelect } = view
  return (
    <>
      {' '}
      {sentence.tokens.map((token, index) => {
        const space = token.spaceBefore ? ' ' : ''
        if (isPunctuation(token)) return <Fragment key={index}>{space + token.text}</Fragment>
        const key = marking?.classify(token)
        // While one category is singled out, its words are highlighted and the others lose
        // their colours. This also helps those who can't tell the colours apart.
        const category =
          solo && key !== solo ? undefined : marking?.categories.find(([k]) => k === key)
        return (
          <Fragment key={index}>
            {space}
            <WordInText
              text={token.text}
              category={category?.[1]}
              isHighlighted={!!solo && key === solo}
              isDimmed={!!solo && key !== solo}
              isSelected={selected?.sentence === sentence && selected.index === index}
              sentence={sentence}
              index={index}
              onSelect={onSelect}
            />
          </Fragment>
        )
      })}
    </>
  )
}

interface WordProps extends Position {
  text: string
  category: Category | undefined
  isHighlighted: boolean
  isDimmed: boolean
  isSelected: boolean
  onSelect: TextView['onSelect']
}

/** Memoized, as there are many words in a text and few of them change at a time */
const WordInText = memo(function WordInText({
  text,
  category,
  isHighlighted,
  isDimmed,
  isSelected,
  sentence,
  index,
  onSelect,
}: WordProps) {
  const className = [styles.word, category && marked.word, isHighlighted && marked.highlighted]
    .filter(Boolean)
    .join(' ')
  return (
    // A tab stop on every word would make the page impossible to get through with a keyboard
    // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions
    <span
      className={className}
      style={category && colourStyle(category.colour)}
      title={category?.label}
      data-dimmed={isDimmed || undefined}
      data-selected={isSelected || undefined}
      onClick={() => onSelect(sentence, index)}
    >
      {text}
    </span>
  )
})
