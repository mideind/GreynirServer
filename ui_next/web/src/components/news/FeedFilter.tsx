import { useSuspenseQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { feedFiltersQuery } from '@/api/queries'
import type { Choice, FeedQuery } from '@/api/types'
import { feedPath } from '@/routes'
import styles from './FeedFilter.module.css'

/** The filter is a sentence with blanks to fill in: "Fréttir um allt frá öllum miðlum" */
export function FeedFilter({ query }: { query: FeedQuery }) {
  const navigate = useNavigate()
  const { data: filters } = useSuspenseQuery(feedFiltersQuery)
  const { topic, source, name } = query
  // A changed filter starts from the newest articles again
  const change = (changes: FeedQuery) =>
    void navigate(feedPath({ topic, source, name, ...changes }))

  return (
    <h1 className={styles.sentence}>
      Fréttir um{' '}
      <Blank
        label="Efnisflokkur"
        all="allt"
        choices={filters.topics}
        value={topic}
        onChange={(value) => change({ topic: value })}
      />{' '}
      frá{' '}
      <Blank
        label="Miðill"
        all="öllum miðlum"
        choices={filters.sources}
        value={source}
        onChange={(value) => change({ source: value })}
      />
      {name && (
        <>
          {' '}
          þar sem{' '}
          <span className={styles.name}>
            {name}
            <Link to={feedPath({ topic, source })} aria-label={`Fjarlægja ${name}`}>
              ×
            </Link>
          </span>{' '}
          kemur fyrir
        </>
      )}
    </h1>
  )
}

interface BlankProps {
  label: string
  /** The choice that filters nothing out */
  all: string
  choices: Choice[]
  value: string | undefined
  onChange: (value: string | undefined) => void
}

function Blank({ label, all, choices, value = '', onChange }: BlankProps) {
  return (
    <select
      className={styles.blank}
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value || undefined)}
    >
      <option value="">{all}</option>
      {choices.map((choice) => (
        <option key={choice.id} value={choice.id}>
          {choice.label}
        </option>
      ))}
    </select>
  )
}
