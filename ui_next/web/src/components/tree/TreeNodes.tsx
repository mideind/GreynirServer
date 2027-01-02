/* The parts of a sentence tree. They are memoized, since most stay put while the tree is moved. */
import { memo } from 'react'
import type { Phrase, Token } from '@/api/types'
import { wordClassColour } from '@/grammar/token'
import { branchPath } from '@/grammar/treeLayout'
import type { TreeNode } from '@/grammar/treeLayout'
import { phraseInfo } from '@/grammar/vocabulary'
import type { Colour } from '@/grammar/vocabulary'
import { colourStyle } from '@/utils/colourStyle'
import marked from '@/components/ui/marked.module.css'
import styles from './TreeView.module.css'
import { splitName } from './nodeSize'

interface BranchProps {
  fromX: number
  fromY: number
  toX: number
  toY: number
  /** Set if the branch is within the phrase that is being looked at */
  colour: Colour | undefined
}

export const Branch = memo(function Branch({ fromX, fromY, toX, toY, colour }: BranchProps) {
  return <path d={branchPath(fromX, fromY, toX, toY)} style={colour && { stroke: colour }} />
})

interface PhraseProps {
  node: TreeNode
  phrase: Phrase
  x: number
  isChosen: boolean
  onChoose: (node: TreeNode) => void
  onHover: (phrase: Phrase | null) => void
  onOpen: () => void
}

/** The tree as a whole can be reached with the keyboard, so its nodes are not tab stops */
export const PhraseNode = memo(
  function PhraseNode({ node, phrase, x, isChosen, onChoose, onHover, onOpen }: PhraseProps) {
    const [name, features] = splitName(phrase.name)
    return (
      <button
        type="button"
        tabIndex={-1}
        className={`${styles.phrase} ${marked.phrase}`}
        aria-pressed={isChosen}
        style={{
          ...colourStyle(phraseInfo(phrase.tag).colour),
          left: x - node.width / 2,
          top: node.y,
          width: node.width,
          height: node.height,
        }}
        onClick={() => onChoose(node)}
        onDoubleClick={onOpen}
        onMouseEnter={() => onHover(phrase)}
        onMouseLeave={() => onHover(null)}
      >
        {name}
        {features && <small>{features}</small>}
      </button>
    )
  },
  (a, b) => a.node === b.node && a.x === b.x && a.isChosen === b.isChosen,
)

interface WordProps {
  node: TreeNode
  token: Token
  label: string
  y: number
  isLit: boolean
  isChosen: boolean
  onChoose: () => void
}

export const WordNode = memo(
  function WordNode({ node, token, label, y, isLit, isChosen, onChoose }: WordProps) {
    return (
      <button
        type="button"
        tabIndex={-1}
        className={`${styles.word} ${marked.word}`}
        aria-pressed={isChosen}
        data-lit={isLit}
        style={{
          ...colourStyle(wordClassColour(token)),
          left: node.x - node.width / 2,
          top: y,
          width: node.width,
          height: node.height,
        }}
        onClick={onChoose}
      >
        {token.text}
        <small>{label}</small>
      </button>
    )
  },
  (a, b) => a.node === b.node && a.y === b.y && a.isLit === b.isLit && a.isChosen === b.isChosen,
)
