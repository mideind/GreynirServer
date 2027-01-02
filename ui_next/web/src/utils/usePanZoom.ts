import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { MouseEvent, PointerEvent } from 'react'
import { useElementSize } from './useElementSize'
import {
  bringIntoView,
  constrain,
  initialView,
  pan,
  viewOf,
  visiblePart,
  wholeView,
  zoom,
} from './viewport'
import type { Point, Rect, Size, View } from './viewport'

/** How far the pointer must move for a click to become a drag */
const DRAG_THRESHOLD = 5
/** The most that a single turn of the wheel can do */
const MAX_WHEEL_STEP = 0.25

type Change = (view: View, screen: Size) => View

/**
 * Move around in a drawing that is larger than its window, by dragging, pinching or
 * with the wheel. The caller draws what is inside, as told by the view.
 *
 * @param wheelZooms Whether the wheel zooms without a key being held down. That is
 * only right for a window that fills the screen, since the page can't scroll past it.
 */
export function usePanZoom(content: Size, { wheelZooms }: { wheelZooms: boolean }) {
  const ref = useRef<HTMLDivElement>(null)
  const screen = useElementSize(ref)
  const { width, height } = content
  // Null until the user moves, so that the view adapts to changes in size
  const [moved, setMoved] = useState<View | null>(null)

  const view = useMemo(() => {
    const drawing = { width, height }
    return screen && constrain(moved ?? initialView(screen, drawing), screen, drawing)
  }, [moved, screen, width, height])

  const change = useCallback(
    (next: Change) => {
      if (!screen) return
      const drawing = { width, height }
      setMoved((current) =>
        constrain(next(current ?? initialView(screen, drawing), screen), screen, drawing),
      )
    },
    [screen, width, height],
  )

  const actions = useMemo(
    () => ({
      zoomBy: (factor: number) =>
        change((v, { width: w, height: h }) => zoom(v, factor, { x: w / 2, y: h / 2 })),
      showAll: () => change((_, size) => wholeView(size, { width, height })),
      showPart: (part: Rect) => change((_, size) => viewOf(part, size)),
      reveal: (part: Rect) => change((v, size) => bringIntoView(v, part, size)),
      /** Put a point of the drawing in the middle */
      centreOn: ({ x, y }: Point) =>
        change(({ scale }, { width: w, height: h }) => ({
          scale,
          x: w / 2 - x * scale,
          y: h / 2 - y * scale,
        })),
    }),
    [change, width, height],
  )

  // React's own wheel listeners are passive, and can't keep the browser from zooming the page
  useEffect(() => {
    const element = ref.current
    if (!element) return
    const onWheel = (e: WheelEvent) => {
      const isSideways = e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)
      const unit = e.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : 1
      if (e.ctrlKey || e.metaKey || (wheelZooms && !isSideways)) {
        // Pinching a trackpad is reported as many small turns with Ctrl held down
        const amount = e.deltaY * unit * (e.ctrlKey ? 0.01 : 0.002)
        const step = Math.min(MAX_WHEEL_STEP, Math.max(-MAX_WHEEL_STEP, amount))
        const at = pointIn(element, e)
        e.preventDefault()
        change((v) => zoom(v, Math.exp(-step), at))
      } else if (isSideways) {
        e.preventDefault()
        change((v) => pan(v, -(e.deltaX || e.deltaY) * unit, 0))
      }
    }
    element.addEventListener('wheel', onWheel, { passive: false })
    return () => element.removeEventListener('wheel', onWheel)
  }, [change, wheelZooms])

  return {
    ref,
    screen,
    view,
    seen: view && screen && visiblePart(view, screen),
    ...actions,
    handlers: useDrag(change),
  }
}

const pointIn = (element: Element, e: { clientX: number; clientY: number }): Point => {
  const { left, top } = element.getBoundingClientRect()
  return { x: e.clientX - left, y: e.clientY - top }
}

const between = (a: Point, b: Point): Point => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y)

/** Dragging with a mouse or a finger, and pinching with two. What is inside can still be clicked. */
function useDrag(change: (next: Change) => void) {
  const pointers = useRef(new Map<number, Point>())
  const isDragging = useRef(false)

  const release = (e: PointerEvent) => void pointers.current.delete(e.pointerId)
  return {
    onPointerDown: (e: PointerEvent) => {
      if (e.pointerType === 'mouse' && e.button !== 0) return
      if (e.isPrimary) {
        pointers.current.clear()
        isDragging.current = false
      }
      pointers.current.set(e.pointerId, pointIn(e.currentTarget, e))
    },
    onPointerMove: (e: PointerEvent) => {
      const before = pointers.current.get(e.pointerId)
      if (!before) return
      // The button was released outside the window
      if (e.pointerType === 'mouse' && !e.buttons) return release(e)
      const now = pointIn(e.currentTarget, e)
      const [other] = [...pointers.current].filter(([id]) => id !== e.pointerId).map(([, p]) => p)
      if (!isDragging.current) {
        if (!other && distance(before, now) < DRAG_THRESHOLD) return
        isDragging.current = true
      }
      // From now on the drawing gets all events, so the nodes in it are not clicked
      e.currentTarget.setPointerCapture(e.pointerId)
      pointers.current.set(e.pointerId, now)
      if (other) {
        const from = between(before, other)
        const to = between(now, other)
        const factor = distance(now, other) / Math.max(1, distance(before, other))
        change((v) => zoom(pan(v, to.x - from.x, to.y - from.y), factor, to))
      } else {
        change((v) => pan(v, now.x - before.x, now.y - before.y))
      }
    },
    onPointerUp: release,
    onPointerCancel: release,
    onClickCapture: (e: MouseEvent) => {
      if (!isDragging.current) return
      isDragging.current = false
      e.stopPropagation()
    },
  }
}
