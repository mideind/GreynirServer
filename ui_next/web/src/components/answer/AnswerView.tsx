import { Link } from 'react-router'
import type { Answer, AnswerOrigin } from '@/api/types'
import { ArticleLinks } from '@/components/news/ArticleLinks'
import { LinkList } from '@/components/news/LinkList'
import { nameItem } from '@/components/news/linkItems'
import { PersonPhoto } from '@/components/news/PersonPhoto'
import { ButtonLink } from '@/components/ui/Button'
import { Column, Columns } from '@/components/ui/Columns'
import { Section } from '@/components/ui/Section'
import { namesIn } from '@/grammar/token'
import { namePath } from '@/routes'
import styles from './AnswerView.module.css'

/** How far to trust an answer depends on where it comes from, so it always says so */
const ORIGINS: Record<AnswerOrigin, string> = {
  news: 'Lesið úr fréttum. Greynir les þær vélrænt, svo villur geta slæðst með.',
  headlines: 'Fréttir sem flestir miðlar hafa sagt frá í dag, og svo þær nýjustu.',
  greynir: 'Reiknað eða flett upp af Greyni.',
  gpt: 'Svar frá mállíkaninu GPT, ekki úr fréttum. Það getur verið rangt þótt það hljómi vel.',
}

export function AnswerView({ answer }: { answer: Answer }) {
  const { origin, source, text, name, photo, alternatives, articles } = answer
  const names = namesIn(answer)
  return (
    <>
      <div className={styles.answer} data-origin={origin}>
        {name && photo && <PersonPhoto name={name.name} photo={photo} />}
        <div>
          <p className={styles.text}>{text}</p>
          <p className={styles.origin}>
            {source && origin === 'greynir' ? `Heimild: ${source}` : ORIGINS[origin]}
          </p>
          {name && (
            <p className={styles.action}>
              <ButtonLink to={namePath(name.kind, name.name)}>{name.name} í fréttum</ButtonLink>
            </p>
          )}
        </div>
      </div>
      {names.length > 0 && (
        <Section title="Nefnt í svarinu">
          <LinkList items={names.map((mentioned) => nameItem(mentioned))} />
        </Section>
      )}
      {(articles.length > 0 || alternatives.length > 0) && (
        <Columns second="narrow">
          <Column>
            {articles.length > 0 && (
              <Section
                title={origin === 'headlines' ? 'Helstu fréttir' : 'Fréttir að baki svarinu'}
              >
                <ArticleLinks articles={articles} />
              </Section>
            )}
          </Column>
          <Column as="aside">
            {alternatives.length > 0 && (
              <Section title="Önnur svör í fréttum" subtitle="Þau geta verið úrelt">
                <ul className={styles.alternatives}>
                  {alternatives.map((other) => (
                    <li key={other.text}>
                      {other.name ? (
                        <Link to={namePath(other.name.kind, other.name.name)}>{other.text}</Link>
                      ) : (
                        other.text
                      )}
                    </li>
                  ))}
                </ul>
              </Section>
            )}
          </Column>
        </Columns>
      )}
    </>
  )
}
