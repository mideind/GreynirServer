/* Finding a word's own form among all its inflected forms */
import type { InflectedForm, Inflection, InflectionTable, Token, Word } from '@/api/types'
import { parseTerminal } from './terminal'
import { featuresOf, isNoun } from './token'
import { isCase } from './vocabulary'

/** The word with a tag that identifies its form. Abbreviations have no tag of
    their own, so it is put together from the terminal. */
export function taggedWord(token: Token, word: Word): Word {
  if (word.tag !== '-' || !isNoun(token)) return word
  const { variants } = parseTerminal(token)
  const wordCase = variants.find(isCase)
  const number = variants.find((v) => v === 'et' || v === 'ft')
  if (!wordCase || !number) return { ...word, tag: '' }
  const article = variants.includes('gr') ? 'gr' : ''
  return { ...word, tag: (wordCase + number).toUpperCase() + article }
}

/** Alternative forms are tagged with a trailing digit, e.g. ÞGFET2 */
const baseTag = (tag: string) => tag.replace(/[23]$/, '')

export interface OwnForm {
  table: InflectionTable
  /** Null if the table applies, but doesn't have the form as it is written */
  form: InflectedForm | null
}

/** The table that a word's form is in, and the form itself. The parser has settled
    on one particular form, identified by its tag, so this is that one only and
    not others that happen to be spelled alike. */
export function findOwnForm({ tables }: Inflection, token: Token, tag: string): OwnForm | null {
  const text = token.text.toLowerCase()
  for (const table of tables) {
    for (const cell of table.rows.flatMap((row) => row.cells)) {
      if (!cell[0] || baseTag(cell[0].tag) !== baseTag(tag)) continue
      const alike = cell.filter((f) => f.form.toLowerCase() === text)
      const only = cell.length === 1 ? cell[0] : undefined
      return { table, form: alike.find((f) => f.tag === tag) ?? alike[0] ?? only ?? null }
    }
  }
  // Even without the exact form, the number of a noun tells which table applies
  if (!isNoun(token)) return null
  const table = featuresOf(token).Tala === 'fleirtala' ? tables.at(-1) : tables[0]
  return table ? { table, form: null } : null
}

/** How an adjective compares, e.g. góð, betri, best. Without a gender, that is the masculine. */
export function comparedForms({ comparison }: Inflection, gender?: string): string[] {
  if (!comparison) return []
  const column = Math.max(
    0,
    comparison.columns.findIndex((c) => c.toLowerCase() === gender),
  )
  return comparison.rows.flatMap((row) => row.cells[column]?.[0]?.form ?? [])
}
