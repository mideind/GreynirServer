/* Which phrases a sentence diagram shows, and at what depth */
import type { Phrase } from '@/api/types'

export type Detail = 'main' | 'all'

export interface PlacedPhrase {
  phrase: Phrase
  depth: number
}

/** Leave out phrases that say nothing the sentence itself or the phrase inside doesn't */
function isRedundant({ tag, children }: Phrase, depth: number): boolean {
  if (depth === 0 && /^(S0|S-MAIN|IP)$/.test(tag)) return true
  return tag === 'VP' && children.length === 1 && typeof children[0] === 'object'
}

export function placePhrases(tree: Phrase, detail: Detail): PlacedPhrase[] {
  const placed: PlacedPhrase[] = []
  const visit = (phrase: Phrase, depth: number) => {
    const shown = !isRedundant(phrase, depth)
    if (shown) placed.push({ phrase, depth })
    const next = shown ? depth + 1 : depth
    // The main phrases are the outermost ones, and those right inside a verb phrase or a clause
    const goDeeper = detail === 'all' || next < 1 || (next < 2 && /^(VP|S|IP)/.test(phrase.tag))
    if (!goDeeper) return
    for (const child of phrase.children) if (typeof child === 'object') visit(child, next)
  }
  visit(tree, 0)
  return placed
}
