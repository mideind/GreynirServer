/* Why does the word look like this? Read off the sentence tree. */
import type { Phrase, Sentence, Token } from '@/api/types'
import { parseTerminal } from './terminal'
import { caseOf, wordClassOf, writtenLemma } from './token'
import { CASES, isCase } from './vocabulary'

/** The phrases around a token, innermost first */
function phrasesAround(tree: Phrase, index: number): Phrase[] {
  const path: Phrase[] = []
  let node: Phrase | number | undefined = tree
  while (typeof node === 'object') {
    path.unshift(node)
    node = node.children.find((child) =>
      typeof child === 'number' ? child === index : child.first <= index && index <= child.last,
    )
  }
  return path
}

const governedCase = (preposition: Token) => parseTerminal(preposition).variants.find(isCase)

/** Explain a word's case, or which case it governs. Empty if there is nothing certain to say. */
export function explain({ tokens, tree }: Sentence, index: number): string {
  const token = tokens[index]
  if (!token) return ''
  const wordClass = wordClassOf(token)

  if (wordClass === 'verb') {
    const { governs } = parseTerminal(token)
    if (!token.word || !governs.length) return ''
    const cases = governs.map((c) => CASES[c].dative).join(' og ')
    return `Sögnin „${writtenLemma(token)}“ stýrir hér ${cases}.`
  }
  if (wordClass === 'preposition') {
    const governed = governedCase(token)
    if (!governed) return ''
    return `Forsetningin „${token.text.toLowerCase()}“ stýrir hér ${CASES[governed].dative}.`
  }

  const ownCase = caseOf(token)
  if (!ownCase || !tree) return ''
  const { dative } = CASES[ownCase]
  const path = phrasesAround(tree, index)

  for (const [depth, phrase] of path.entries()) {
    const { tag } = phrase
    if (tag.startsWith('NP-POSS')) {
      return ownCase === 'ef'
        ? 'Stendur í eignarfalli af því að það er eignarfallsliður með nafnorðinu á undan.'
        : ''
    }
    if (tag.startsWith('PP')) {
      const head = tokens[phrase.first]
      if (!head || wordClassOf(head) !== 'preposition' || governedCase(head) !== ownCase) return ''
      const preposition = head.text.toLowerCase()
      return `Stendur í ${dative} af því að forsetningin „${preposition}“ stýrir því falli.`
    }
    if (tag === 'NP-SUBJ') {
      return ownCase === 'nf'
        ? 'Stendur í nefnifalli af því að það er frumlag, eða hluti af frumlagi.'
        : `Þetta er frumlag í aukafalli: sögnin krefst þess að frumlagið standi í ${dative}.`
    }
    if (tag === 'NP-OBJ' || tag === 'NP-IOBJ') {
      // The governing verb is the nearest one that takes this case
      for (const outer of path.slice(depth + 1)) {
        const verb = tokens
          .slice(outer.first, outer.last + 1)
          .find((t) => wordClassOf(t) === 'verb' && parseTerminal(t).governs.includes(ownCase))
        if (verb?.word) {
          return `Stendur í ${dative} af því að það er andlag sagnarinnar „${writtenLemma(verb)}“.`
        }
      }
      return `Er andlag í setningunni og stendur í ${dative}.`
    }
    if (tag === 'NP-PRD') return `Er sagnfylling og lagar sig að frumlaginu, í ${dative}.`
    if (/^(CP|IP|S)/.test(tag)) return ''
  }
  return ''
}
