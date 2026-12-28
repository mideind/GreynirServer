import { useCallback } from 'react'

const STORAGE_KEY = 'thema'

/** Switch between light and dark. The choice lives on the root element, where the
    stylesheet reads it, and index.html restores it before the first paint. */
export function useThemeToggle(): () => void {
  return useCallback(() => {
    const root = document.documentElement
    const isDark = root.dataset.theme
      ? root.dataset.theme === 'dark'
      : matchMedia('(prefers-color-scheme: dark)').matches
    root.dataset.theme = isDark ? 'light' : 'dark'
    try {
      localStorage.setItem(STORAGE_KEY, root.dataset.theme)
    } catch {
      // Storage is unavailable: the choice lasts until the page is reloaded
    }
  }, [])
}
