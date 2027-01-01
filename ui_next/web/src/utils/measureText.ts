const context = document.createElement('canvas').getContext('2d')

/** The width of a text in pixels, for those who must place it themselves */
export function textWidth(text: string, font: string): number {
  if (!context) return text.length * 10
  context.font = font
  return Math.ceil(context.measureText(text).width)
}
