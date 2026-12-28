import { useSyncExternalStore } from 'react'

/** The width at which the stylesheets put columns one above the other */
const query = matchMedia('(max-width: 960px)')

function subscribe(onChange: () => void) {
  query.addEventListener('change', onChange)
  return () => query.removeEventListener('change', onChange)
}

export const useIsNarrow = () => useSyncExternalStore(subscribe, () => query.matches)
