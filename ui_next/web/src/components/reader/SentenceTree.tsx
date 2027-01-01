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

interface WordProps {
  sentence: Sentence
  selected?: Position | null
  onSelect?: (sentence: Sentence, index: number) => void
}

interface Props extends WordProps {
  tree: Phrase
  controls?: ReactNode
  wordLabel: (token: Token) => string
  note?: ReactNode
}

const wordClassLabel = (token: Token) => (isPunctuation(token) ? '' : wordClassName(token))
const terminalLabel = (token: Token) => (isPunctuation(token) ? '' : (token.terminal ?? ''))

interface SimpleTreeProps extends WordProps {
  tree: Phrase
  controls: ReactNode
  onShowParseTree: () => void
}

/** The tree with the phrases that are taught in school */
export function SimpleTree({ onShowParseTree, ...props }: SimpleTreeProps) {
  return (
    <>
      <ExpandableTree wordLabel={wordClassLabel} {...props} />
      <button type="button" className={styles.link} onClick={onShowParseTree}>
        Sýna innra þáttunartré Greynis
      </button>
    </>
  )
}

interface ParseTreeProps extends WordProps {
  /** Go back to the simple tree */
  onLeave: () => void
}

/** The tree as the parser builds it, with every rule of its grammar that was used. Most
    users aren't expected to understand it, so it says what it is and how to get back. */
export function ParseTree({ sentence, onLeave, ...props }: ParseTreeProps) {
  const { data, isPending } = useQuery(grammarTreeQuery(sentenceText(sentence)))
  return (
    <div className={styles.parse}>
      <h3>Innra þáttunartré</h3>
      <p className={styles.explanation}>
        Þetta er hrá niðurstaða þáttarans, með heitum úr málfræði Greynis. Hún nýtist helst þeim sem
        vinna að málfræðinni eða leita að villum.{' '}
        <button type="button" className={styles.link} onClick={onLeave}>
          Sýna einfalt tré
        </button>
      </p>
      {data ? (
        <ExpandableTree
          {...props}
          // It has usually been split into the same words as before
          sentence={isSameText(sentence, data.sentence) ? sentence : data.sentence}
          tree={data.tree}
          wordLabel={terminalLabel}
          note={
            data.combinations > 1 &&
            `Greynir valdi þetta tré úr ${formatApproximately(data.combinations)} mögulegum.`
          }
        />
      ) : isPending ? (
        <Loading>Greini setninguna aftur …</Loading>
      ) : (
        <p>Ekki tókst að búa til þáttunartré fyrir þessa setningu.</p>
      )}
    </div>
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
