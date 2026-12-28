import { Fragment, useRef } from 'react'
import type { InflectedForm, InflectionTable } from '@/api/types'
import styles from './InflectionTables.module.css'
import { useStacking } from './useStacking'

interface Props {
  tables: InflectionTable[]
  /** The form to mark. It must be one of those in the tables, not merely spelled the same. */
  ownForm?: InflectedForm | null
}

/** Inflection tables that belong together, such as the singular and the plural.
    Long compounds don't fit side by side in a narrow column. Rather than break the
    forms, which are the whole point of the tables, their columns are then stacked. */
export function InflectionTables({ tables, ownForm }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const isStacked = useStacking(container)
  return (
    <div ref={container}>
      {tables.map((table) => (
        <table key={table.title} className={styles.table} data-stacked={isStacked}>
          <caption>{table.title}</caption>
          {isStacked && table.columns.length > 1 ? (
            <StackedRows table={table} ownForm={ownForm} />
          ) : (
            <Rows table={table} ownForm={ownForm} />
          )}
        </table>
      ))}
    </div>
  )
}

interface RowsProps {
  table: InflectionTable
  ownForm?: InflectedForm | null
}

function Rows({ table, ownForm }: RowsProps) {
  return (
    <>
      <thead>
        <tr>
          {/* oxlint-disable-next-line jsx-a11y/control-has-associated-label -- an empty corner */}
          <td />
          {table.columns.map((column) => (
            <th key={column} scope="col">
              {column}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.rows.map(({ label, cells }) => (
          <tr key={label}>
            <th scope="row">{label}</th>
            {cells.map((forms, i) => (
              <Cell key={table.columns[i]} forms={forms} ownForm={ownForm} />
            ))}
          </tr>
        ))}
      </tbody>
    </>
  )
}

/** One column after the other, each with a heading of its own */
function StackedRows({ table, ownForm }: RowsProps) {
  return table.columns.map((column, i) => (
    <tbody key={column}>
      <tr>
        <th scope="rowgroup" colSpan={2} className={styles.columnHeading}>
          {column}
        </th>
      </tr>
      {table.rows.map(({ label, cells }) => {
        const forms = cells[i] ?? []
        return (
          forms.length > 0 && (
            <tr key={label}>
              <th scope="row">{label}</th>
              <Cell forms={forms} ownForm={ownForm} />
            </tr>
          )
        )
      })}
    </tbody>
  ))
}

function Cell({ forms, ownForm }: { forms: InflectedForm[]; ownForm?: InflectedForm | null }) {
  return (
    <td>
      {forms.map((form, i) => (
        <Fragment key={form.tag + form.form}>
          {i > 0 && ' / '}
          {form === ownForm ? <mark>{form.form}</mark> : form.form}
        </Fragment>
      ))}
    </td>
  )
}
