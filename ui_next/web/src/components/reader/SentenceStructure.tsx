import { SegmentedControl } from '@/components/ui/SegmentedControl'
import type { Phrase, Sentence } from '@/api/types'
import { useStoredChoice } from '@/utils/useStoredChoice'
import { SentenceDiagram } from './SentenceDiagram'
import { ParseTree, SimpleTree } from './SentenceTree'
import { SIMPLE_STRUCTURES } from './structures'
import type { Structure } from './structures'
import type { Position } from './useReader'

const CHOICES: Structure[] = [...SIMPLE_STRUCTURES.map(({ value }) => value), 'parse']

interface Props {
  sentence: Sentence
  tree: Phrase
  /** What to show until the user has made a choice, which is then remembered */
  initialStructure?: Structure
  /** For the words, if there is somewhere to show more about them */
  selected?: Position | null
  onSelect?: (sentence: Sentence, index: number) => void
}

/** How a sentence is built, as a diagram or a tree */
export function SentenceStructure({
  sentence,
  tree,
  initialStructure = 'main',
  selected,
  onSelect,
}: Props) {
  const [structure, setStructure] = useStoredChoice('bygging', CHOICES, initialStructure)
  const wordProps = { sentence, selected, onSelect }
  if (structure === 'parse')
    return <ParseTree {...wordProps} onLeave={() => setStructure('tree')} />

  const controls = (
    <SegmentedControl
      small
      label="Framsetning"
      segments={SIMPLE_STRUCTURES}
      value={structure}
      onChange={setStructure}
    />
  )
  if (structure === 'tree')
    return (
      <SimpleTree
        {...wordProps}
        tree={tree}
        controls={controls}
        onShowParseTree={() => setStructure('parse')}
      />
    )
  return (
    <SentenceDiagram
      key={structure}
      tokens={sentence.tokens}
      tree={tree}
      detail={structure}
      controls={controls}
      onSelect={(index) => onSelect?.(sentence, index)}
    />
  )
}
