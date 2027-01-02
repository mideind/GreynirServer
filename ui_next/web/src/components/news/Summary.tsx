import type { Article, Language } from '@/api/types'
import { Muted } from '@/components/ui/Muted'
import { Section } from '@/components/ui/Section'
import { SegmentedControl } from '@/components/ui/SegmentedControl'
import { useStoredChoice } from '@/utils/useStoredChoice'
import styles from './Summary.module.css'

/** The headings are translated too, for readers who don't know Icelandic */
const TEXTS: Record<Language, { label: string; title: string; note: string }> = {
  is: { label: 'Íslenska', title: 'Í stuttu máli', note: 'Vélræn samantekt' },
  en: { label: 'English', title: 'In brief', note: 'Machine-generated summary' },
  pl: { label: 'Polski', title: 'W skrócie', note: 'Streszczenie wygenerowane automatycznie' },
}
const LANGUAGES: readonly Language[] = ['is', 'en', 'pl']

/** What an article says, in the language that the reader chose last */
export function Summary({ summaries }: Pick<Article, 'summaries'>) {
  const [preferred, setPreferred] = useStoredChoice('tungumal', LANGUAGES, 'is')
  const available = LANGUAGES.filter((language) => summaries[language])
  const language = available.includes(preferred) ? preferred : available[0]
  if (!language) return null
  const { title, note } = TEXTS[language]
  return (
    <div lang={language}>
      <Section title={title}>
        {available.length > 1 && (
          <div className={styles.languages}>
            <SegmentedControl
              label="Tungumál samantektar"
              segments={available.map((value) => ({ value, label: TEXTS[value].label }))}
              value={language}
              onChange={setPreferred}
              small
            />
          </div>
        )}
        <p className={styles.text}>{summaries[language]}</p>
        <Muted>{note}</Muted>
      </Section>
    </div>
  )
}
