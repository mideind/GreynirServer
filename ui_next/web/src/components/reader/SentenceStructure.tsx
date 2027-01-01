import { SegmentedControl } from '@/components/ui/SegmentedControl'
import type { Phrase, Sentence } from '@/api/types'
import { useStoredChoice } from '@/utils/useStoredChoice'
import { SentenceDiagram } from './SentenceDiagram'
import { GrammarTree, SimpleTree } from './SentenceTree'
import { STRUCTURES } from './structures'
import type { Position } from './useReader'

interface Props {
  sentence: Sentence
  tree: Phrase
  /** For the words, if there is somewhere to show more about them */
  selected?: Position | null
  onSelect?: (sentence: Sentence, index: number) => void
}

/** How a sentence is built, as a diagram or a tree */
export function SentenceStructure({ sentence, tree, selected, onSelect }: Props) {
  const [structure, setStructure] = useStoredChoice(
    'bygging',
    STRUCTURES.map(({ value }) => value),
    'main',
  )
  const controls = (
    <SegmentedControl
      small
      label="Framsetning"
      segments={STRUCTURES}
      value={structure}
      onChange={setStructure}
    />
  )
  const treeProps = { controls, selected, onSelect }
  switch (structure) {
    case 'tree':
      return <SimpleTree sentence={sentence} tree={tree} {...treeProps} />
    case 'grammar':
      return <GrammarTree sentence={sentence} {...treeProps} />
    default:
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
}
