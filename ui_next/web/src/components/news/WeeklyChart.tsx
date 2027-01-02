import type { Mentions } from '@/api/types'
import { Section } from '@/components/ui/Section'
import { useTooltip } from '@/components/ui/useTooltip'
import { formatArticleCount, formatDay, formatNumericDay } from '@/utils/format'
import styles from './WeeklyChart.module.css'

/** How often a name or a word has been in the news, week by week */
export function WeeklyChart({ total, weeks }: Pick<Mentions, 'total' | 'weeks'>) {
  const { tipProps, tooltip } = useTooltip()
  const most = Math.max(1, ...weeks.map((week) => week.count))
  const isWholeYear = weeks.length > 8
  return (
    <Section
      title={isWholeYear ? 'Fréttir síðasta árið' : 'Fréttir síðustu átta vikur'}
      subtitle={`${formatArticleCount(total)}, talið eftir vikum`}
    >
      <div
        className={styles.chart}
        role="img"
        aria-label={`Fjöldi frétta á viku síðustu ${weeks.length} vikur, mest ${most}`}
      >
        {weeks.map(({ start, count }) => (
          <span key={start} {...tipProps(`Vikan frá ${formatNumericDay(start)}: ${count}`)}>
            <i style={{ height: `${(100 * count) / most}%` }} />
          </span>
        ))}
      </div>
      <p className={styles.axis}>
        <span>{weeks[0] && formatDay(weeks[0].start)}</span>
        {total > 0 && <span>mest {most} á viku</span>}
        <span>í dag</span>
      </p>
      {tooltip}
    </Section>
  )
}
