import type { Token } from '@/api/types'
import { caseOf, highlightOf, wordClassOf } from '@/grammar/token'
import { CASES, HIGHLIGHTS, WORD_CLASSES } from '@/grammar/vocabulary'
import type { Category } from '@/grammar/vocabulary'

/** Ways to look at a text */
export type Lens = 'read' | 'names' | 'classes' | 'cases' | 'sentences'

export const LENSES: { value: Lens; label: string }[] = [
  { value: 'read', label: 'Lesa' },
  { value: 'names', label: 'Nöfn og tölur' },
  { value: 'classes', label: 'Orðflokkar' },
  { value: 'cases', label: 'Föll' },
  { value: 'sentences', label: 'Setningar' },
]

/** How a lens marks the words of a text */
export interface Marking {
  /** All the categories, in the order of the legend */
  categories: [key: string, category: Category][]
  /** The key of a word's category, or null to leave it unmarked */
  classify: (token: Token) => string | null
}

const MARKINGS: Partial<Record<Lens, Marking>> = {
  names: { categories: Object.entries(HIGHLIGHTS), classify: highlightOf },
  classes: { categories: Object.entries(WORD_CLASSES), classify: wordClassOf },
  cases: { categories: Object.entries(CASES), classify: caseOf },
}

export const markingOf = (lens: Lens): Marking | null => MARKINGS[lens] ?? null
