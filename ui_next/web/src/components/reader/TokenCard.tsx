import { skipToken, useQuery } from '@tanstack/react-query'
import { briefQuery, inflectionQuery } from '@/api/queries'
import type { NameLink, Sentence, Token, Word } from '@/api/types'
import { FactList } from '@/components/news/FactList'
import { PersonPhoto } from '@/components/news/PersonPhoto'
import { Button, ButtonLink } from '@/components/ui/Button'
import { Muted } from '@/components/ui/Muted'
import { WordCard } from '@/components/word/WordCard'
import { explain } from '@/grammar/explain'
import { findOwnForm, taggedWord } from '@/grammar/inflection'
import {
  describeToken,
  featuresOf,
  highlightOf,
  isInflected,
  nameOf,
  wordClassColour,
  wordClassName,
  writtenLemma,
} from '@/grammar/token'
import { namePath, wordPath } from '@/routes'
import type { Position } from './useReader'

interface Props {
  position: Position
  onClose: () => void
  /** Absent if the sentence is already on display */
  onShowSentence?: (sentence: Sentence) => void
}

/** Everything there is to say about a word in a text */
export function TokenCard({ position: { sentence, index }, onClose, onShowSentence }: Props) {
  const token = sentence.tokens[index]
  if (!token) return null
  return (
    <TokenCardContent
      token={token}
      sentence={sentence}
      explanation={explain(sentence, index)}
      onClose={onClose}
      onShowSentence={onShowSentence}
    />
  )
}

interface ContentProps extends Omit<Props, 'position'> {
  token: Token
  sentence: Sentence
  explanation: string
}

function TokenCardContent({ token, sentence, explanation, onClose, onShowSentence }: ContentProps) {
  const word = token.word && isInflected(token) ? taggedWord(token, token.word) : null
  const { data: inflection } = useInflection(word, token.text)
  const name = nameLinkOf(token)

  return (
    <WordCard
      word={token.text}
      wordClass={{ name: wordClassName(token), colour: wordClassColour(token) }}
      details={describeToken(token)}
      explanation={explanation}
      inflection={inflection}
      ownForm={inflection && word && findOwnForm(inflection, token, word.tag)}
      gender={featuresOf(token).Kyn}
      onClose={onClose}
      actions={
        <>
          {name ? (
            <ButtonLink to={namePath(name.kind, name.name)}>{name.name} í fréttum</ButtonLink>
          ) : (
            token.word &&
            token.inNews && (
              <ButtonLink
                to={wordPath(token.word.category, writtenLemma(token), inflection?.binId)}
              >
                {writtenLemma(token)} í fréttum
              </ButtonLink>
            )
          )}
          {onShowSentence && sentence.tree && (
            <Button onClick={() => onShowSentence(sentence)}>Skoða setninguna</Button>
          )}
        </>
      }
    >
      {name && name.kind !== 'place' && <Brief {...name} />}
    </WordCard>
  )
}

/** The card is useful without the inflection, so nothing waits for it or fails with it */
function useInflection(word: Word | null, text: string) {
  const query = inflectionQuery(word ?? { category: '', lemma: '', tag: '' }, text)
  return useQuery({ ...query, queryFn: word ? query.queryFn : skipToken })
}

function nameLinkOf(token: Token): NameLink | null {
  const kind = highlightOf(token)
  return kind && kind !== 'number' ? { kind, name: nameOf(token) } : null
}

function Brief({ kind, name }: NameLink) {
  const { data: brief } = useQuery(briefQuery(kind, name))
  if (!brief) return null
  const { facts, photo } = brief
  return (
    <>
      {photo && <PersonPhoto name={name} photo={photo} />}
      {facts.length > 0 && (
        <div>
          <Muted>{kind === 'person' ? 'Titlar' : 'Lýsingar'} í fréttum:</Muted>
          <FactList facts={facts.map((text) => ({ text }))} />
        </div>
      )}
    </>
  )
}
