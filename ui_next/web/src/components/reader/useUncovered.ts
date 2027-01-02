import { useEffect } from 'react'
import type { RefObject } from 'react'

/** The distance to keep between the word and the card */
const MARGIN = 24

/** On small screens, the card for a word lies over the text. Scroll the word up from under it,
    also when the card grows because more has been found out about the word. */
export function useUncovered(
  card: RefObject<HTMLElement | null>,
  /** What the card is about. The word itself is found by its mark. */
  selected: object | null,
) {
  useEffect(() => {
    const element = card.current
    if (!selected || !element || getComputedStyle(element).position !== 'fixed') return
    const observer = new ResizeObserver(() => {
      const word = document.querySelector('[data-selected]')
      if (!word) return
      const covered =
        word.getBoundingClientRect().bottom + MARGIN - element.getBoundingClientRect().top
      if (covered > 0) window.scrollBy({ top: covered })
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [card, selected])
}
