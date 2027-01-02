import { memo } from 'react'
import type { PointerEvent } from 'react'
import { isPhrase } from '@/grammar/treeLayout'
import type { TreeLayout } from '@/grammar/treeLayout'
import { phraseInfo } from '@/grammar/vocabulary'
import type { Point, Rect } from '@/utils/viewport'
import styles from './Minimap.module.css'

interface Props {
  layout: TreeLayout
  /** The part that is in view */
  seen: Rect
  onMove: (centre: Point) => void
}

/** The whole tree in miniature, to see where one is and to move by dragging */
export function Minimap({ layout, seen, onMove }: Props) {
  const { width, height } = layout
  const move = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    onMove({
      x: ((e.clientX - box.left) / box.width) * width,
      y: ((e.clientY - box.top) / box.height) * height,
    })
  }
  const left = Math.max(0, seen.left)
  const top = Math.max(0, seen.top)
  return (
    // The keyboard has other ways to move, so this is only for pointing at
    <svg
      className={styles.minimap}
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      aria-hidden="true"
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId)
        move(e)
      }}
      onPointerMove={(e) => e.currentTarget.hasPointerCapture(e.pointerId) && move(e)}
    >
      <Miniature layout={layout} />
      <rect
        className={styles.seen}
        x={left}
        y={top}
        width={Math.max(0, Math.min(width, seen.left + seen.width) - left)}
        height={Math.max(0, Math.min(height, seen.top + seen.height) - top)}
      />
    </svg>
  )
}

const Miniature = memo(function Miniature({ layout: { nodes } }: { layout: TreeLayout }) {
  return nodes.map(({ item, x, y, width, height }, i) => (
    <rect
      key={i}
      x={x - width / 2}
      y={y}
      width={width}
      height={height}
      style={{ fill: isPhrase(item) ? phraseInfo(item.tag).colour : 'var(--ink)' }}
      opacity={isPhrase(item) ? 0.6 : 0.35}
    />
  ))
})
