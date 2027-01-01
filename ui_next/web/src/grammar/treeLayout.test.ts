import { describe, expect, it } from 'vitest'
import type { Phrase } from '@/api/types'
import { branchPath, isPhrase, layoutTree, neighbour, xInView } from './treeLayout'
import type { TreeItem, TreeNode } from './treeLayout'

const phrase = (
  name: string,
  first: number,
  last: number,
  children: Phrase['children'],
): Phrase => ({
  tag: '',
  name,
  first,
  last,
  children,
})

const LONG = 'TilvísunarsetningMeðMjögLönguHeiti'

// One word with a very long name above it, beside short ones, and a chain
const tree = phrase('S', 0, 4, [
  phrase(LONG, 0, 0, [0]),
  phrase('VP', 1, 3, [1, phrase(LONG, 2, 2, [phrase(LONG, 2, 2, [2])]), 3]),
  4,
])
const sizeOf = (item: TreeItem) =>
  isPhrase(item) ? { width: item.name.length * 9, height: 26 } : { width: 40, height: 48 }
const layout = layoutTree(tree, sizeOf)
const { nodes } = layout

const overlap = (a: TreeNode, b: TreeNode, ax = a.x, bx = b.x) =>
  Math.abs(ax - bx) < (a.width + b.width) / 2 && a.y < b.y + b.height && b.y < a.y + a.height
const pairs = nodes.flatMap((a, i) => nodes.slice(i + 1).map((b) => [a, b] as const))
const words = nodes.filter(({ item }) => !isPhrase(item))

describe('layoutTree', () => {
  it('never lets nodes touch, however long their names are', () => {
    expect(pairs.filter(([a, b]) => overlap(a, b))).toEqual([])
  })
  it('keeps everything inside the drawing', () => {
    for (const { x, y, width, height } of nodes) {
      expect(x - width / 2).toBeGreaterThanOrEqual(0)
      expect(x + width / 2).toBeLessThanOrEqual(layout.width)
      expect(y + height).toBeLessThanOrEqual(layout.height)
    }
  })
  it('puts the words in order on one row at the bottom', () => {
    expect(words.map(({ item }) => item)).toEqual([0, 1, 2, 3, 4])
    expect(new Set(words.map(({ y }) => y))).toEqual(new Set([layout.wordsTop]))
    expect(words.map(({ x }) => x)).toEqual(words.map(({ x }) => x).toSorted((a, b) => a - b))
  })
  it('draws lines only through the stretch of the child, below the turn', () => {
    expect(branchPath(100, 26, 300, 200)).toBe('M100 26C100 43 300 43 300 60V200')
  })
})

describe('xInView', () => {
  const [root] = nodes
  it('keeps the name of a wide phrase in sight', () => {
    if (!root) throw new Error('no root')
    const to = layout.width
    const x = xInView(root, to - 200, to)
    expect(x).toBeGreaterThan(to - 200)
    expect(xInView(root, 0, to)).toBe(root.x)
  })
  it('never moves names on top of each other', () => {
    for (let from = -300; from < layout.width; from += 25)
      expect(
        pairs.filter(([a, b]) =>
          overlap(a, b, xInView(a, from, from + 400), xInView(b, from, from + 400)),
        ),
      ).toEqual([])
  })
})

describe('neighbour', () => {
  const [root] = nodes
  const [firstWord, secondWord] = words
  it('follows the arrow keys', () => {
    if (!root || !firstWord) throw new Error('no nodes')
    expect(neighbour(nodes, root, 'ArrowUp')).toBeUndefined()
    expect(neighbour(nodes, root, 'ArrowDown')?.parent).toBe(root)
    expect(neighbour(nodes, firstWord, 'ArrowRight')).toBe(secondWord)
    expect(neighbour(nodes, firstWord, 'ArrowLeft')).toBeUndefined()
  })
})
