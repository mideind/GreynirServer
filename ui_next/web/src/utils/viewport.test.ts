import { describe, expect, it } from 'vitest'
import {
  VIEW_MARGIN,
  bringIntoView,
  constrain,
  initialView,
  pan,
  viewOf,
  visiblePart,
  wholeView,
  zoom,
} from './viewport'

const screen = { width: 700, height: 500 }
const wide = { width: 4000, height: 900 }
const small = { width: 300, height: 200 }

describe('viewport', () => {
  it('starts at the beginning, at a size that can be read', () => {
    expect(initialView(screen, wide)).toEqual({ x: VIEW_MARGIN, y: VIEW_MARGIN, scale: 1 })
    expect(initialView(screen, { width: 800, height: 400 }).scale).toBeCloseTo(660 / 800)
  })
  it('centres what is smaller than the screen', () => {
    expect(initialView(screen, small)).toEqual({ x: 200, y: 150, scale: 1 })
  })
  it('shows all of a wide drawing', () => {
    const seen = visiblePart(wholeView(screen, wide), screen)
    expect(seen.left).toBeLessThanOrEqual(0)
    expect(seen.left + seen.width).toBeGreaterThanOrEqual(wide.width)
  })
  it('does not lose the drawing outside the screen', () => {
    const far = constrain(pan(initialView(screen, wide), -99999, -99999), screen, wide)
    const seen = visiblePart(far, screen)
    expect(seen.left + seen.width).toBeCloseTo(wide.width + VIEW_MARGIN)
    expect(seen.top + seen.height).toBeCloseTo(wide.height + VIEW_MARGIN)
  })
  it('zooms around a point', () => {
    const before = { x: -500, y: -100, scale: 1 }
    const after = zoom(before, 1.5, { x: 200, y: 50 })
    expect((200 - after.x) / after.scale).toBeCloseTo(700)
    expect((50 - after.y) / after.scale).toBeCloseTo(150)
  })
  it('fills the screen with a part', () => {
    const part = { left: 1000, top: 100, width: 1320, height: 300 }
    const seen = visiblePart(viewOf(part, screen), screen)
    expect(seen.left).toBeLessThan(1000)
    expect(seen.left + seen.width).toBeGreaterThan(2320)
  })
  it('moves no further than it has to', () => {
    const view = { x: 0, y: 0, scale: 1 }
    const near = { left: 100, top: 100, width: 50, height: 20 }
    expect(bringIntoView(view, near, screen)).toEqual(view)
    expect(bringIntoView(view, { ...near, left: 900 }, screen).x).toBe(700 - VIEW_MARGIN - 950)
  })
})
