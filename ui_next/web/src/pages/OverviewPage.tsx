import { useSuspenseQuery } from '@tanstack/react-query'
import { overviewQuery } from '@/api/queries'
import { BarList } from '@/components/news/BarList'
import { IcelandMap } from '@/components/news/IcelandMap'
import { LinkList } from '@/components/news/LinkList'
import { nameItem } from '@/components/news/linkItems'
import { Column, Columns } from '@/components/ui/Columns'
import { PageHeading } from '@/components/ui/PageHeading'
import { Section } from '@/components/ui/Section'
import { wordPath } from '@/routes'

const MAX_PLACES = 14
const MAX_COUNTRIES = 15

export function OverviewPage() {
  const { data } = useSuspenseQuery(overviewQuery)
  const { words, people, places } = data
  return (
    <>
      <PageHeading>Fólk, staðir og orð í fréttum vikunnar</PageHeading>
      <Columns second="equal">
        <Column>
          {words.length > 0 && (
            <Section
              title="Orð vikunnar"
              subtitle="Nafnorð sem koma óvenju oft fyrir, miðað við vikurnar fjórar á undan"
            >
              <LinkList
                large
                items={words.map(({ lemma, category, count }) => ({
                  label: lemma,
                  to: wordPath(category, lemma),
                  kind: 'word',
                  count,
                }))}
              />
            </Section>
          )}
          <Section title="Fólk" subtitle="Fjöldi frétta síðustu sjö daga">
            <BarList kind="person" items={people} />
          </Section>
        </Column>
        <Column>
          <Section title="Ísland" subtitle="Stærri punktur, fleiri fréttir">
            <IcelandMap places={places.iceland} />
            <LinkList
              items={places.iceland
                .slice(0, MAX_PLACES)
                .map(({ name, count }) => nameItem({ kind: 'place', name }, count))}
            />
          </Section>
          <Section title="Önnur lönd" subtitle="Fjöldi frétta síðustu sjö daga">
            <BarList kind="place" items={places.abroad.slice(0, MAX_COUNTRIES)} />
          </Section>
        </Column>
      </Columns>
    </>
  )
}
