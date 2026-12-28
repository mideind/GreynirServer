import { Activity } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { CaseQuiz } from '@/components/grammar/CaseQuiz'
import { TextAnalysis } from '@/components/grammar/TextAnalysis'
import { PageHeading } from '@/components/ui/PageHeading'
import { SegmentedControl } from '@/components/ui/SegmentedControl'
import styles from './GrammarPage.module.css'

type Tab = 'greina' | 'aefa'

const TABS: { value: Tab; label: string }[] = [
  { value: 'greina', label: 'Greina texta' },
  { value: 'aefa', label: 'Æfa föllin' },
]

/** The tab is in the address, so that it can be linked to */
export function GrammarPage() {
  const { hash } = useLocation()
  const navigate = useNavigate()
  const tab: Tab = hash === '#aefa' ? 'aefa' : 'greina'
  // Activity keeps the text and the score when switching between the tabs
  const mode = (own: Tab) => (own === tab ? 'visible' : 'hidden')
  return (
    <>
      <PageHeading>Málfræði</PageHeading>
      <div className={styles.tabs}>
        <SegmentedControl
          label="Málfræði"
          segments={TABS}
          value={tab}
          onChange={(value) =>
            void navigate({ hash: value }, { replace: true, preventScrollReset: true })
          }
        />
      </div>
      <Activity mode={mode('greina')}>
        <TextAnalysis />
      </Activity>
      <Activity mode={mode('aefa')}>
        <CaseQuiz />
      </Activity>
    </>
  )
}
