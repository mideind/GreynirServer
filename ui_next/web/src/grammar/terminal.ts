import type { Token } from '@/api/types'
import { isCase } from './vocabulary'
import type { Case } from '@/api/types'

export interface Terminal {
  /** The word category, or an empty string if the token didn't match a terminal */
  category: string
  /** Grammatical features of the word itself */
  variants: string[]
  /** The cases that a verb governs */
  governs: Case[]
}

const NONE: Terminal = { category: '', variants: [], governs: [] }

/** Split a terminal such as so_1_þf_et_p3 or 'vera:so'_et_p3 into its parts */
export function parseTerminal({ terminal }: Token): Terminal {
  const match = terminal?.match(/^(?:["'][^"']*:([^"':]+)["']|["'][^"']*["']|([^_]+))(.*)$/)
  if (!match) return NONE
  const category = match[1] ?? match[2] ?? ''
  const variants = (match[3] ?? '').replace('lh_nt', 'lhnt').split('_').filter(Boolean)
  if (category === 'so' && /^\d$/.test(variants[0] ?? '')) {
    // The cases after the number are those that the verb governs, not its own
    const end = 1 + Number(variants[0])
    return {
      category,
      variants: variants.slice(end),
      governs: variants.slice(1, end).filter(isCase),
    }
  }
  return { category, variants, governs: [] }
}
