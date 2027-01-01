/** Ways to show how a sentence is built, from the simplest to the most detailed */
export type SimpleStructure = 'main' | 'all' | 'tree'

/** The parse tree isn't one more step in that order. It is what the parser itself makes, in
    terms of its own grammar, and mostly of use to those who work on the grammar. */
export type Structure = SimpleStructure | 'parse'

export const SIMPLE_STRUCTURES: { value: SimpleStructure; label: string }[] = [
  { value: 'main', label: 'Meginliðir' },
  { value: 'all', label: 'Allir liðir' },
  { value: 'tree', label: 'Tré' },
]
