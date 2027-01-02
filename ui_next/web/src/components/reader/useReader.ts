import { useMemo, useReducer } from 'react'
import type { Sentence } from '@/api/types'
import type { Lens } from './lenses'

/** A word, by its place in a sentence */
export interface Position {
  sentence: Sentence
  index: number
}

export interface ReaderState {
  lens: Lens
  /** The only category of words to show in colour, if one has been singled out */
  solo: string | null
  selected: Position | null
  /** Sentences whose diagrams are open */
  open: ReadonlySet<Sentence>
  /** A sentence to scroll to */
  revealed: Sentence | null
}

type Action =
  | { type: 'lens'; lens: Lens }
  | { type: 'solo'; category: string }
  | { type: 'select'; position: Position | null }
  | { type: 'toggle'; sentence: Sentence }
  | { type: 'reveal'; sentence: Sentence }

function reduce(state: ReaderState, action: Action): ReaderState {
  switch (action.type) {
    case 'lens':
      return { ...state, lens: action.lens, solo: null, open: new Set(), revealed: null }
    case 'solo':
      return { ...state, solo: state.solo === action.category ? null : action.category }
    case 'select':
      return { ...state, selected: action.position }
    case 'toggle': {
      const open = new Set(state.open)
      if (!open.delete(action.sentence)) open.add(action.sentence)
      return { ...state, open }
    }
    case 'reveal':
      return {
        ...state,
        lens: 'sentences',
        solo: null,
        open: new Set([action.sentence]),
        revealed: action.sentence,
      }
  }
}

/** The state of a reader. It starts with plain text, unless there is a sentence to show first. */
export function useReader(initialSentence?: Sentence) {
  const [state, dispatch] = useReducer(reduce, initialSentence, (sentence): ReaderState => ({
    lens: sentence ? 'sentences' : 'read',
    solo: null,
    selected: null,
    open: new Set(sentence && [sentence]),
    revealed: null,
  }))
  const actions = useMemo(
    () => ({
      setLens: (lens: Lens) => dispatch({ type: 'lens', lens }),
      toggleSolo: (category: string) => dispatch({ type: 'solo', category }),
      select: (sentence: Sentence, index: number) =>
        dispatch({ type: 'select', position: { sentence, index } }),
      deselect: () => dispatch({ type: 'select', position: null }),
      toggleDiagram: (sentence: Sentence) => dispatch({ type: 'toggle', sentence }),
      /** Go to a sentence and open its diagram */
      reveal: (sentence: Sentence) => dispatch({ type: 'reveal', sentence }),
    }),
    [],
  )
  return [state, actions] as const
}
