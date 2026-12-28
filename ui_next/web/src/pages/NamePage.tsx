import { useSuspenseQuery } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { nameQuery } from '@/api/queries'
import type { NameKind, NameSubject } from '@/api/types'
import { ArticleList } from '@/components/news/ArticleList'
import { BarList } from '@/components/news/BarList'
import { FactList } from '@/components/news/FactList'
import { IcelandMap } from '@/components/news/IcelandMap'
import { PersonPhoto } from '@/components/news/PersonPhoto'
import { WeeklyChart } from '@/components/news/WeeklyChart'
import { Column, Columns } from '@/components/ui/Columns'
import { SubjectHeading } from '@/components/ui/PageHeading'
import { Section } from '@/components/ui/Section'
import { formatNumber, formatShortDay } from '@/utils/format'

const CAVEAT = 'Lesið úr textanum sjálfum, svo villur geta slæðst með'

/** Everything about a person, a place or something else with a name */
export function NamePage({ kind }: { kind: NameKind }) {
  const { '*': name = '' } = useParams()
  const { data: subject } = useSuspenseQuery(nameQuery(kind, name))
  const { mentions } = subject
  return (
    <>
      <SubjectHeading
        title={subject.name}
        lead={leadOf(subject)}
        picture={subject.photo && <PersonPhoto name={subject.name} photo={subject.photo} />}
      />
      <Columns second="narrow">
        <Column>
          <WeeklyChart total={mentions.total} weeks={mentions.weeks} />
          <ArticleList title="Nýjustu fréttir" articles={mentions.articles} showDay />
        </Column>
        <Column as="aside">
          <NameAside subject={subject} />
        </Column>
      </Columns>
    </>
  )
}

function leadOf({ titles, definitions }: NameSubject): string | undefined {
  const [definition] = definitions
  return titles[0]?.title ?? (definition && `${definition.verb} ${definition.definition}`)
}

function NameAside({ subject }: { subject: NameSubject }) {
  const { name, location, titles, definitions, mentions } = subject
  return (
    <>
      {location && <IcelandMap places={[{ name, count: mentions.total, ...location }]} />}
      {titles.length > 1 && (
        <Section title="Nefnt í fréttum sem" subtitle={CAVEAT}>
          <FactList
            facts={titles.map(({ title, count, last }) => ({
              text: title,
              detail: `${formatNumber(count)} sinnum, síðast ${formatShortDay(last).toLowerCase()}`,
            }))}
          />
        </Section>
      )}
      {definitions.length > 0 && (
        <Section title="Hvað segja fréttirnar?" subtitle={CAVEAT}>
          <FactList
            facts={definitions.map(({ verb, definition }) => ({
              text: `${name} ${verb} ${definition}`,
            }))}
          />
        </Section>
      )}
      {mentions.related.length > 0 && (
        <Section title="Oft nefnd í sömu fréttum" subtitle="Fjöldi sameiginlegra frétta">
          <BarList kind="person" items={mentions.related} />
        </Section>
      )}
    </>
  )
}
