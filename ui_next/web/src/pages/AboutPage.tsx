import { useSuspenseQuery } from '@tanstack/react-query'
import { aboutQuery } from '@/api/queries'
import { AboutText } from '@/components/about/AboutText'
import { FactList } from '@/components/news/FactList'
import { Column, Columns } from '@/components/ui/Columns'
import { PageHeading } from '@/components/ui/PageHeading'
import { Section } from '@/components/ui/Section'
import { formatNumber } from '@/utils/format'
import styles from './AboutPage.module.css'

export function AboutPage() {
  const { data } = useSuspenseQuery(aboutQuery)
  const { articles, parsed, sources, versions } = data
  const figures = [{ text: formatNumber(articles), detail: 'Fjöldi frétta og greina í safninu' }]
  if (parsed !== null)
    figures.push({
      text: Math.round(parsed * 100) + '%',
      detail: 'Hlutfall málsgreina síðustu 30 daga sem Greynir fann tré fyrir',
    })
  return (
    <>
      <PageHeading>Um Greyni</PageHeading>
      <Columns second="narrow">
        <AboutText />
        <Column as="aside">
          <Section title="Greynir í tölum">
            <FactList facts={figures} />
          </Section>
          <Section title="Miðlar" subtitle="Þeir sem Greynir hefur lesið síðustu 30 daga">
            <p className={styles.sources}>{sources.join(', ')}.</p>
          </Section>
          <Section title="Útgáfur">
            <FactList
              facts={versions.map(({ name, version, repository }) => ({
                text: name,
                detail: version,
                href: 'https://github.com/' + repository,
              }))}
            />
          </Section>
        </Column>
      </Columns>
    </>
  )
}
