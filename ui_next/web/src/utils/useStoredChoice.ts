import { useState } from 'react'

/** State that is remembered between visits. It must be one of the given options. */
export function useStoredChoice<T extends string>(
  key: string,
  options: readonly T[],
  initial: T,
): [T, (choice: T) => void] {
  const [choice, setChoice] = useState(() => read(key, options) ?? initial)
  return [
    choice,
    (next) => {
      setChoice(next)
      try {
        localStorage.setItem(key, next)
      } catch {
        // Storage is unavailable: the choice lasts until the page is left
      }
    },
  ]
}

function read<T extends string>(key: string, options: readonly T[]): T | undefined {
  try {
    const stored = localStorage.getItem(key)
    return options.find((option) => option === stored)
  } catch {
    return undefined
  }
}
