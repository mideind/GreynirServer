import { useState } from 'react'

/** The icon of a news site. Not all of them have one. */
export function SourceIcon({ domain }: { domain: string }) {
  const [isMissing, setIsMissing] = useState(false)
  if (isMissing) return null
  return (
    <img
      src={`/api/source-icons/${domain}.png`}
      alt=""
      width="16"
      height="16"
      loading="lazy"
      onError={() => setIsMissing(true)}
    />
  )
}
