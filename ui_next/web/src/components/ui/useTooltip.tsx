import { useState } from 'react'
import type { ReactNode, SyntheticEvent } from 'react'
import { createPortal } from 'react-dom'
import styles from './useTooltip.module.css'

interface Tip {
  text: string
  left: number
  top: number
}

const EDGE = 90

interface Tooltip {
  /** Event handlers for an element that should show the text when pointed at */
  tipProps: (text: string) => {
    onMouseEnter: (e: SyntheticEvent<Element>) => void
    onMouseLeave: () => void
    onFocus: (e: SyntheticEvent<Element>) => void
    onBlur: () => void
  }
  /** The tooltip itself, to be rendered anywhere */
  tooltip: ReactNode
}

/** One tooltip, shared by many small marks such as the bars of a chart */
export function useTooltip(): Tooltip {
  const [tip, setTip] = useState<Tip | null>(null)
  const hide = () => setTip(null)
  return {
    tipProps: (text) => {
      const show = (e: SyntheticEvent<Element>) => {
        const box = e.currentTarget.getBoundingClientRect()
        const middle = box.left + box.width / 2
        setTip({ text, top: box.top, left: Math.min(innerWidth - EDGE, Math.max(EDGE, middle)) })
      }
      return { onMouseEnter: show, onMouseLeave: hide, onFocus: show, onBlur: hide }
    },
    tooltip:
      tip &&
      createPortal(
        <div className={styles.tooltip} style={{ left: tip.left, top: tip.top }}>
          {tip.text}
        </div>,
        document.body,
      ),
  }
}
