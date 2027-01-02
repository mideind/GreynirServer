import { useMemo, useState } from 'react'
import type { KeyboardEvent, ReactNode } from 'react'
import type { Phrase, Token } from '@/api/types'
import { Button } from '@/components/ui/Button'
import { isPhrase, layoutTree, neighbour, xInView } from '@/grammar/treeLayout'
import type { TreeNode } from '@/grammar/treeLayout'
import { phraseInfo } from '@/grammar/vocabulary'
import { usePanZoom } from '@/utils/usePanZoom'
import { VIEW_MARGIN, initialView } from '@/utils/viewport'
import type { Rect } from '@/utils/viewport'
import { Minimap } from './Minimap'
import { Branch, PhraseNode, WordNode } from './TreeNodes'
import styles from './TreeView.module.css'
import { sizeOf } from './nodeSize'

const ZOOM_STEP = 1.3
/** How near the edge the names may come that follow along */
const EDGE = 6

interface Props {
  tokens: Token[]
  tree: Phrase
  /** What it says below each word */
  wordLabel: (token: Token) => string
  /** The word that is being looked at, by its index */
  selectedWord?: number | null
  onSelectWord: (index: number) => void
  /** Fill the available space, rather than being as high as the tree needs */
  fill?: boolean
  /** Beside the buttons that zoom */
  controls?: ReactNode
  onExpand?: () => void
  /** Shown below the tree until a phrase is chosen */
  note?: ReactNode
}

/** The phrase itself, and everything in it down to the words */
const extentOf = (node: TreeNode, bottom: number): Rect => ({
  left: node.left,
  top: node.y,
  width: node.right - node.left,
  height: bottom - node.y,
})

const boxOf = ({ x, y, width, height }: TreeNode): Rect => ({
  left: x - width / 2,
  top: y,
  width,
  height,
})

/** A sentence tree that can be moved around in, and zoomed */
export function TreeView({
  tokens,
  tree,
  wordLabel,
  selectedWord,
  onSelectWord,
  fill = false,
  controls,
  onExpand,
  note,
}: Props) {
  const layout = useMemo(
    () => layoutTree(tree, (item) => sizeOf(item, tokens, wordLabel)),
    [tree, tokens, wordLabel],
  )
  const { nodes, width, height } = layout
  const { ref, screen, view, seen, zoomBy, showAll, showPart, reveal, centreOn, handlers } =
    usePanZoom(layout, { wheelZooms: fill })
  /** The node that the arrow keys start from. If it is a phrase, it is also explained. */
  const [current, setCurrent] = useState<TreeNode | null>(null)
  const [hovered, setHovered] = useState<Phrase | null>(null)
  const chosen = current && isPhrase(current.item) ? current.item : null
  const lit = hovered ?? chosen

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return
    if (e.key.startsWith('Arrow')) {
      const next = current ? neighbour(nodes, current, e.key) : nodes[0]
      if (next) {
        setCurrent(next)
        reveal(boxOf(next))
      }
    } else if (e.key === '+' || e.key === '=') zoomBy(ZOOM_STEP)
    else if (e.key === '-') zoomBy(1 / ZOOM_STEP)
    else if (e.key === '0') showAll()
    else if (e.key === 'Enter' && current && !isPhrase(current.item)) onSelectWord(current.item)
    else return
    e.preventDefault()
  }

  // In a deep tree the words stay at the bottom edge, and phrases disappear behind them
  const wordRow = height - layout.wordsTop
  const bottom = seen ? seen.top + seen.height : 0
  const wordsTop = Math.min(layout.wordsTop, bottom - wordRow - VIEW_MARGIN / 2)
  const areWordsPinned = wordsTop < layout.wordsTop
  const from = seen?.left ?? 0
  const to = from + (seen?.width ?? 0)
  const nameX = (node: TreeNode) => xInView(node, from + EDGE, to - EDGE)
  const isWhole = !seen || (seen.width >= width && seen.height >= height)

  const natural = screen ? initialView(screen, layout).scale : 1

  return (
    <div className={styles.tree} data-fill={fill}>
      <div className={styles.toolbar}>
        {controls}
        <div className={styles.buttons}>
          <Button aria-label="Minnka" title="Minnka" onClick={() => zoomBy(1 / ZOOM_STEP)}>
            −
          </Button>
          <Button aria-label="Stækka" title="Stækka" onClick={() => zoomBy(ZOOM_STEP)}>
            +
          </Button>
          <Button onClick={showAll}>Allt tréð</Button>
          {onExpand && <Button onClick={onExpand}>Fylla skjáinn</Button>}
        </div>
      </div>
      {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions -- the keyboard moves between nodes */}
      <div
        ref={ref}
        className={styles.canvas}
        style={fill ? undefined : { height: `min(${height * natural + 2 * VIEW_MARGIN}px, 70vh)` }}
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        tabIndex={0}
        role="group"
        aria-label="Setningartré. Farðu um það með örvalyklunum."
        onKeyDown={onKeyDown}
        {...handlers}
      >
        {view && (
          <div
            className={styles.drawing}
            style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})` }}
          >
            <svg className={styles.branches} aria-hidden="true">
              {nodes.map((node, i) => {
                const { parent } = node
                if (!parent) return null
                const fromY = parent.y + parent.height
                const toY = isPhrase(node.item) ? node.y : wordsTop
                // Otherwise the phrase is hidden behind the words
                return (
                  fromY < toY && (
                    <Branch
                      key={i}
                      fromX={nameX(parent)}
                      fromY={fromY}
                      toX={nameX(node)}
                      toY={toY}
                      colour={lit && isInside(node, lit) ? phraseInfo(lit.tag).colour : undefined}
                    />
                  )
                )
              })}
            </svg>
            {nodes.map(
              (node, i) =>
                isPhrase(node.item) && (
                  <PhraseNode
                    key={i}
                    node={node}
                    phrase={node.item}
                    x={nameX(node)}
                    isChosen={node === current}
                    onChoose={setCurrent}
                    onHover={setHovered}
                    onOpen={() => showPart(extentOf(node, height))}
                  />
                ),
            )}
            {areWordsPinned && (
              <div
                className={styles.shelf}
                style={{
                  left: from,
                  top: wordsTop - 8,
                  width: to - from,
                  height: bottom - wordsTop + 8,
                }}
              />
            )}
            {nodes.map((node, i) => {
              const { item } = node
              const token = isPhrase(item) ? undefined : tokens[item]
              if (isPhrase(item) || !token) return null
              return (
                <WordNode
                  key={i}
                  node={node}
                  token={token}
                  label={wordLabel(token)}
                  y={wordsTop}
                  isLit={!!lit && lit.first <= item && item <= lit.last}
                  isChosen={node === current || item === selectedWord}
                  onChoose={() => {
                    setCurrent(node)
                    onSelectWord(item)
                  }}
                />
              )
            })}
          </div>
        )}
      </div>
      {!isWhole && seen && <Minimap layout={layout} seen={seen} onMove={centreOn} />}
      <div className={styles.caption} aria-live="polite">
        {current && chosen ? (
          <>
            <p>
              <b>{chosen.name}.</b> {phraseInfo(chosen.tag).description}
              {chosen.score !== undefined && ` Stig: ${chosen.score}.`}
            </p>
            <button type="button" onClick={() => showPart(extentOf(current, height))}>
              Sýna aðeins þennan lið
            </button>
          </>
        ) : (
          <p>{note || 'Dragðu tréð til og smelltu á liði og orð til að vita meira um þau.'}</p>
        )}
      </div>
    </div>
  )
}

function isInside(node: TreeNode, phrase: Phrase): boolean {
  for (let outer = node.parent; outer; outer = outer.parent) if (outer.item === phrase) return true
  return false
}
