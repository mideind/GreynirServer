import { useState } from 'react'
import type { Photo } from '@/api/types'
import styles from './PersonPhoto.module.css'

/** A photo of a person, with its origin. Old photos may be gone, and then nothing is shown. */
export function PersonPhoto({ name, photo }: { name: string; photo: Photo }) {
  const [missingUrl, setMissingUrl] = useState<string>()
  if (missingUrl === photo.url) return null
  return (
    <figure className={styles.photo}>
      <img
        src={photo.url}
        width={photo.width}
        height={photo.height}
        alt={name}
        referrerPolicy="no-referrer"
        onError={() => setMissingUrl(photo.url)}
      />
      <figcaption>
        Úr myndaleit:{' '}
        <a href={photo.page} rel="noopener noreferrer" target="_blank">
          {photo.site}
        </a>
      </figcaption>
    </figure>
  )
}
