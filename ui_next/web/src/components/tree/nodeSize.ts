/* How much room the text of a node needs. The fonts and margins must match TreeView.module.css. */
import type { Token } from '@/api/types'
import { isPhrase } from '@/grammar/treeLayout'
import type { Box, TreeItem } from '@/grammar/treeLayout'
import { textWidth } from '@/utils/measureText'

const UI = '"Schibsted Grotesk", system-ui, sans-serif'
const NAME_FONT = '600 13px ' + UI
const SMALL_FONT = '400 11.5px ' + UI
const WORD_FONT = '400 20px Newsreader, Georgia, serif'

const PHRASE_PADDING = 22
const WORD_PADDING = 14

/** In the full grammar, the name of a phrase is followed by features, as in Nl_et_p3_nf_kk */
export function splitName(name: string): [name: string, features: string] {
  const [base = '', ...features] = name.split('_')
  return [base, features.join(' ')]
}

export function sizeOf(item: TreeItem, tokens: Token[], wordLabel: (token: Token) => string): Box {
  if (isPhrase(item)) {
    const [name, features] = splitName(item.name)
    const width = Math.max(textWidth(name, NAME_FONT), textWidth(features, SMALL_FONT))
    return { width: width + PHRASE_PADDING, height: features ? 40 : 26 }
  }
  const token = tokens[item]
  if (!token) return { width: 0, height: 0 }
  const width = Math.max(textWidth(token.text, WORD_FONT), textWidth(wordLabel(token), SMALL_FONT))
  return { width: width + WORD_PADDING, height: 48 }
}
