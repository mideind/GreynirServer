/* Where the phrases and words of a sentence tree go when it is drawn from the top down */
import type { Phrase } from '@/api/types'

export interface Box {
  width: number
  height: number
}

/** A phrase, or a word by its index in the sentence */
export type TreeItem = Phrase | number

export interface TreeNode extends Box {
  item: TreeItem
  parent: TreeNode | null
  children: TreeNode[]
  /** The middle of the node, and its top edge */
  x: number
  y: number
  /** The stretch of the drawing that belongs to this node and those below it, and to no others */
  left: number
  right: number
}

export interface TreeLayout extends Box {
  /** Each phrase comes before those inside it, and words are in the order of the sentence */
  nodes: TreeNode[]
  /** The top edge of the row of words */
  wordsTop: number
}

/** The room between a phrase and those inside it, where the lines spread out */
export const BRANCH_GAP = 34
/** A phrase that only holds one other is drawn close to it, as full trees have long chains of them */
const CHAIN_GAP = 9
const COLUMN_GAP = 10

export const isPhrase = (item: TreeItem): item is Phrase => typeof item === 'object'

/**
 * Nodes can never touch each other, however long their names are: every phrase has a
 * stretch of its own, at least as wide as its name and as everything inside it. The
 * words are all at the bottom, so that the sentence can be read there.
 */
export function layoutTree(tree: Phrase, sizeOf: (item: TreeItem) => Box): TreeLayout {
  const nodes: TreeNode[] = []

  const measure = (item: TreeItem, parent: TreeNode | null): TreeNode => {
    const node: TreeNode = {
      ...sizeOf(item),
      item,
      parent,
      children: [],
      x: 0,
      y: 0,
      left: 0,
      right: 0,
    }
    nodes.push(node)
    if (isPhrase(item)) node.children = item.children.map((child) => measure(child, node))
    // For now the stretch begins at zero
    node.right = Math.max(
      node.width + COLUMN_GAP,
      node.children.reduce((sum, child) => sum + child.right, 0),
    )
    return node
  }

  let depth = 0
  const place = (node: TreeNode, left: number, width: number, top: number) => {
    node.left = left
    node.y = top
    const { children } = node
    const spare = width - children.reduce((sum, child) => sum + child.right, 0)
    node.right = left + width
    const bottom = top + node.height
    if (isPhrase(node.item)) depth = Math.max(depth, bottom)
    const [only] = children
    const gap = children.length === 1 && only && isPhrase(only.item) ? CHAIN_GAP : BRANCH_GAP
    let childLeft = left
    for (const child of children) {
      const childWidth = child.right + spare / children.length
      place(child, childLeft, childWidth, bottom + gap)
      childLeft += childWidth
    }
    const middle = ((children[0]?.x ?? 0) + (children.at(-1)?.x ?? 0)) / 2
    node.x = children.length ? within(node, middle) : left + width / 2
  }

  const root = measure(tree, null)
  const { right: width } = root
  place(root, 0, width, 0)
  const wordsTop = depth + BRANCH_GAP
  let wordHeight = 0
  for (const node of nodes)
    if (!isPhrase(node.item)) {
      node.y = wordsTop
      wordHeight = Math.max(wordHeight, node.height)
    }
  return { nodes, width, height: wordsTop + wordHeight, wordsTop }
}

/** The place nearest to x where a node is still inside its own stretch */
function within({ left, right, width }: TreeNode, x: number): number {
  const reach = (width + COLUMN_GAP) / 2
  return Math.min(right - reach, Math.max(left + reach, x))
}

/**
 * Where to draw a phrase when only a part of the tree is in view. Its name follows
 * along as far as its stretch allows, so one can always see what the words belong to.
 */
export function xInView(node: TreeNode, from: number, to: number): number {
  if (!isPhrase(node.item)) return node.x
  const reach = (node.width + COLUMN_GAP) / 2
  if (to - from < 2 * reach) return node.x
  return within(node, Math.min(to - reach, Math.max(from + reach, node.x)))
}

/**
 * A line from a phrase to one of its children. It goes sideways only right below the
 * phrase, where there is nothing else, and then straight down in the child's stretch.
 */
export function branchPath(fromX: number, fromY: number, toX: number, toY: number): string {
  const turn = Math.min(BRANCH_GAP, toY - fromY)
  const middle = fromY + turn / 2
  return `M${fromX} ${fromY}C${fromX} ${middle} ${toX} ${middle} ${toX} ${fromY + turn}` + `V${toY}`
}

/** The node to go to from another with an arrow key */
export function neighbour(nodes: TreeNode[], node: TreeNode, key: string): TreeNode | undefined {
  if (key === 'ArrowUp') return node.parent ?? undefined
  if (key === 'ArrowDown') return node.children[0]
  const step = key === 'ArrowRight' ? 1 : -1
  const row = isPhrase(node.item)
    ? (node.parent?.children ?? []).filter(({ item }) => isPhrase(item))
    : nodes.filter(({ item }) => !isPhrase(item))
  return row[row.indexOf(node) + step]
}
