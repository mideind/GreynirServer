import styles from './BinCredit.module.css'

interface Props {
  binId: number
  /** The word in BÍN that a compound was inflected like, if the compound isn't there itself */
  pattern: string | null
}

/** Where the inflection comes from, with a link to it */
export function BinCredit({ binId, pattern }: Props) {
  const link = {
    href: 'https://bin.arnastofnun.is/beyging/' + binId,
    target: '_blank',
    rel: 'noopener',
    title: 'Opna í BÍN í nýjum flipa',
  }
  return (
    <p className={styles.credit}>
      {pattern ? (
        <>
          Samsett orð, beygt eins og{' '}
          <a {...link}>
            <b>{pattern}</b>
          </a>
        </>
      ) : (
        <a {...link}>Úr Beygingarlýsingu íslensks nútímamáls</a>
      )}
    </p>
  )
}
