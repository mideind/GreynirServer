/* Looking at a part of a large drawing: the arithmetic of moving and zooming */

export interface Size {
  width: number
  height: number
}

export interface Point {
  x: number
  y: number
}

/** A point p in the drawing is seen at p * scale + (x, y) on the screen */
export interface View extends Point {
  scale: number
}

export interface Rect extends Size {
  left: number
  top: number
}

export const VIEW_MARGIN = 20
const MIN_SCALE = 0.3
const MAX_SCALE = 3
/** Text that is made smaller than this is hard to read */
const READABLE_SCALE = 0.7

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

/** The scale at which the drawing just fits, but never larger than life */
const scaleToFit = (screen: Size, content: Size) =>
  Math.min(
    1,
    (screen.width - 2 * VIEW_MARGIN) / content.width,
    (screen.height - 2 * VIEW_MARGIN) / content.height,
  )

/** Keep the drawing from being lost outside the screen, or zoomed beyond use */
export function constrain(view: View, screen: Size, content: Size): View {
  const scale = clamp(view.scale, Math.min(MIN_SCALE, scaleToFit(screen, content)), MAX_SCALE)
  const spareX = screen.width - content.width * scale
  const spareY = screen.height - content.height * scale
  return {
    scale,
    x: spareX >= 2 * VIEW_MARGIN ? spareX / 2 : clamp(view.x, spareX - VIEW_MARGIN, VIEW_MARGIN),
    y: spareY >= 2 * VIEW_MARGIN ? spareY / 2 : clamp(view.y, spareY - VIEW_MARGIN, VIEW_MARGIN),
  }
}

/** All of the drawing */
export const wholeView = (screen: Size, content: Size): View =>
  constrain({ x: 0, y: 0, scale: scaleToFit(screen, content) }, screen, content)

/** The full width if it can be read that way, and otherwise the beginning at full size */
export function initialView(screen: Size, content: Size): View {
  const scale = Math.min(1, (screen.width - 2 * VIEW_MARGIN) / content.width)
  return constrain(
    { x: VIEW_MARGIN, y: VIEW_MARGIN, scale: scale >= READABLE_SCALE ? scale : 1 },
    screen,
    content,
  )
}

export const pan = (view: View, dx: number, dy: number): View => ({
  ...view,
  x: view.x + dx,
  y: view.y + dy,
})

/** Zoom so that whatever is at the given point on the screen stays there */
export function zoom(view: View, factor: number, { x, y }: Point): View {
  const scale = clamp(view.scale * factor, 0.01, MAX_SCALE)
  const change = scale / view.scale
  return { scale, x: x - (x - view.x) * change, y: y - (y - view.y) * change }
}

/** Fill the screen with a part of the drawing */
export function viewOf(part: Rect, screen: Size): View {
  const scale = scaleToFit(screen, part)
  return {
    scale,
    x: (screen.width - part.width * scale) / 2 - part.left * scale,
    y: VIEW_MARGIN - part.top * scale,
  }
}

/** Move no further than needed to bring a part of the drawing into view */
export function bringIntoView(view: View, part: Rect, screen: Size): View {
  const shift = (start: number, length: number, available: number) => {
    const end = start + length
    if (start < VIEW_MARGIN) return VIEW_MARGIN - start
    return end > available - VIEW_MARGIN ? available - VIEW_MARGIN - end : 0
  }
  const { scale } = view
  return pan(
    view,
    shift(part.left * scale + view.x, part.width * scale, screen.width),
    shift(part.top * scale + view.y, part.height * scale, screen.height),
  )
}

/** The part of the drawing that is on the screen */
export const visiblePart = ({ x, y, scale }: View, screen: Size): Rect => ({
  left: -x / scale,
  top: -y / scale,
  width: screen.width / scale,
  height: screen.height / scale,
})
