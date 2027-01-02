import { useLayoutEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'

/** Whether the tables in a container are too wide for it, and should be stacked.
    It is all of them or none, so that they keep the same layout. */
export function useStacking(container: RefObject<HTMLElement | null>): boolean {
  const [isStacked, setIsStacked] = useState(false)
  // How wide the container must be for the tables to fit side by side again
  const neededWidth = useRef(0)

  useLayoutEffect(() => {
    const element = container.current
    if (!element) return
    const measure = () => {
      const available = element.clientWidth
      // Tables that are folded away have no width until they are unfolded
      if (!available) return
      if (neededWidth.current) {
        if (available < neededWidth.current) return
        neededWidth.current = 0
        setIsStacked(false)
        return
      }
      const widest = Math.max(...[...element.children].map((table) => table.scrollWidth))
      if (widest > available + 1) {
        neededWidth.current = widest
        setIsStacked(true)
      }
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    // The tables also change size when they are stacked or unstacked
    for (const table of element.children) observer.observe(table)

    // Widths measured before the typeface arrived are not to be relied on
    let isCurrent = true
    void document.fonts.ready.then(() => {
      if (!isCurrent) return
      neededWidth.current = 0
      setIsStacked(false)
      measure()
    })
    return () => {
      isCurrent = false
      observer.disconnect()
    }
  }, [container])

  return isStacked
}
