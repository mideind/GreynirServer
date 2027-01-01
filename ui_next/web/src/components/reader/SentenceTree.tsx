import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { grammarTreeQuery } from '@/api/queries'
import type { Phrase, Sentence, Token } from '@/api/types'
import { TreeView } from '@/components/tree/TreeView'
import { Loading } from '@/components/ui/Loading'
import { FullScreen } from '@/components/ui/FullScreen'
import { isPunctuation, sentenceText, wordClassName } from '@/grammar/token'
import { formatApproximately } from '@/utils/format'
import styles from './SentenceTree.module.css'
import { TokenCard } from './TokenCard'
import type { Position } from './useReader'

interface CommonProps {
  sentence: Sentence
  controls: ReactNode
  selected?: Position | null
  onSelect?: (sentence: Sentence, index: number) => void
}

interface Props extends CommonProps {
  tree: Phrase
  wordLabel: (token: Token) => string
  note?: ReactNode
}

const wordClassLabel = (token: Token) => (isPunctuation(token) ? '' : wordClassName(token))
const terminalLabel = (token: Token) => (isPunctuation(token) ? '' : (token.terminal ?? ''))

/** The tree with the phrases that are taught in school */
export function SimpleTree(props: CommonProps & { tree: Phrase }) {
  return <ExpandableTree wordLabel={wordClassLabel} {...props} />
}

/** The tree as the parser builds it, with every rule of its grammar that was used */
export function GrammarTree({ sentence, controls, ...props }: CommonProps) {
  const { data, isPending } = useQuery(grammarTreeQuery(sentenceText(sentence)))
  if (!data)
    return (
      <div className={styles.waiting}>
        {controls}
        {isPending ? (
          <Loading>Greini setninguna aftur …</Loading>
        ) : (
          <p>Ekki tókst að búa til ítarlegt tré fyrir þessa setningu.</p>
        )}
      </div>
    )
  return (
    <ExpandableTree
      {...props}
      // It has usually been split into the same words as before
      sentence={isSameText(sentence, data.sentence) ? sentence : data.sentence}
      tree={data.tree}
      wordLabel={terminalLabel}
      controls={controls}
      note={
        data.combinations > 1
          ? `Greynir valdi þetta tré úr ${formatApproximately(data.combinations)} mögulegum. Heitin eru úr málfræði hans sjálfs.`
          : 'Heiti liðanna eru úr málfræði Greynis sjálfs.'
      }
    />
  )
}

const isSameText = (a: Sentence, b: Sentence) =>
  a.tokens.length === b.tokens.length && a.tokens.every((t, i) => t.text === b.tokens[i]?.text)

/** A tree within the text, which can also be opened over the whole screen */
function ExpandableTree({ sentence, tree, selected, onSelect, controls, ...props }: Props) {
  const [isExpanded, setIsExpanded] = useState(false)
  const view = { ...props, tokens: sentence.tokens, tree }
  return (
    <>
      <TreeView
        {...view}
        controls={controls}
        selectedWord={selected?.sentence === sentence ? selected.index : null}
        onSelectWord={(index) => onSelect?.(sentence, index)}
        onExpand={() => setIsExpanded(true)}
      />
      {isExpanded && (
        <FullScreen title={sentenceText(sentence)} onClose={() => setIsExpanded(false)}>
          <LargeTree {...view} sentence={sentence} />
        </FullScreen>
      )}
    </>
  )
}

type LargeTreeProps = Omit<Props, 'controls' | 'selected' | 'onSelect'>

/** The card for a word has to be here too, as nothing else can be seen */
function LargeTree({ sentence, ...props }: LargeTreeProps) {
  const [selected, setSelected] = useState<number | null>(null)
  return (
    <div className={styles.large}>
      <TreeView
        {...props}
        fill
        tokens={sentence.tokens}
        selectedWord={selected}
        onSelectWord={setSelected}
      />
      {selected !== null && (
        <div className={styles.card}>
          <TokenCard position={{ sentence, index: selected }} onClose={() => setSelected(null)} />
        </div>
      )}
    </div>
  )
}
