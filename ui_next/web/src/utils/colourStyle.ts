import type { CSSProperties } from 'react'
import type { Colour } from '@/grammar/vocabulary'

/** Hand a colour over to the stylesheet, where it is known as --colour */
export const colourStyle = (colour: Colour) => ({ '--colour': colour }) as CSSProperties
