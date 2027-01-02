import type { Inflection, InflectionTable } from '@/api/types'
import { comparedForms } from '@/grammar/inflection'
import type { OwnForm } from '@/grammar/inflection'
import { BinCredit } from './BinCredit'
import { InflectionTables } from './InflectionTables'
import styles from './WordInflection.module.css'

interface Props {
  inflection: Inflection
  own?: OwnForm | null
  gender?: string
}

/** How a word inflects. If it is known in what form the word stands, the table with that
    form comes first and the others are folded away, as adjectives and verbs have many. */
export function WordInflection({ inflection, own, gender }: Props) {
  const { tables, binId, pattern } = inflection
  if (!tables.length) return null
  const compared = comparedForms(inflection, gender)
  return (
    <div className={styles.inflection}>
      {own && <InflectionTables tables={[own.table]} ownForm={own.form} />}
      {compared.length > 0 && (
        <p className={styles.comparison}>
          <span>Stigbreyting</span> {compared.join(' – ')}
        </p>
      )}
      {!own && <GroupedTables tables={tables} />}
      {own && tables.length > 1 && (
        <Fold title="Aðrar beygingarmyndir">
          <GroupedTables tables={tables.filter((table) => table !== own.table)} />
        </Fold>
      )}
      {binId && <BinCredit binId={binId} pattern={pattern} />}
    </div>
  )
}

/** The main tables, and the less common ones folded away in groups */
function GroupedTables({ tables }: { tables: InflectionTable[] }) {
  const groups = Map.groupBy(tables, (table) => table.group)
  const main = groups.get(null) ?? []
  return (
    <>
      <InflectionTables tables={main} />
      {[...groups].map(
        ([name, members]) =>
          name && (
            <Fold key={name} title={name}>
              <InflectionTables tables={members} />
            </Fold>
          ),
      )}
    </>
  )
}

function Fold({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <details className={styles.fold}>
      <summary>{title}</summary>
      {children}
    </details>
  )
}
