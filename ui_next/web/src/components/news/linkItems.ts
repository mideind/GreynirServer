import type { NameKind, NameLink } from '@/api/types'
import { namePath } from '@/routes'

export interface LinkListItem {
  label: string
  to: string
  /** Decides the colour of the line below */
  kind: NameKind | 'word'
  count?: number
}

export const nameItem = ({ kind, name }: NameLink, count?: number): LinkListItem => ({
  label: name,
  to: namePath(kind, name),
  kind,
  count,
})
