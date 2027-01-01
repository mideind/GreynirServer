/** Ways to show how a sentence is built, from the simplest to the most detailed */
export type Structure = 'main' | 'all' | 'tree' | 'grammar'

export const STRUCTURES: { value: Structure; label: string }[] = [
  { value: 'main', label: 'Meginliðir' },
  { value: 'all', label: 'Allir liðir' },
  { value: 'tree', label: 'Tré' },
  { value: 'grammar', label: 'Ítarlegt tré' },
]
