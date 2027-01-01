import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { quizQuery } from '@/api/queries'
import type { Case, QuizQuestion } from '@/api/types'
import { SentenceStructure } from '@/components/reader/SentenceStructure'
import { Button } from '@/components/ui/Button'
import { Loading } from '@/components/ui/Loading'
import { Muted } from '@/components/ui/Muted'
import { explain } from '@/grammar/explain'
import { CASES, CASE_ORDER } from '@/grammar/vocabulary'
import { articlePath } from '@/routes'
import styles from './CaseQuiz.module.css'

/** An endless quiz on the cases of words in today's news */
export function CaseQuiz() {
  // Any number that hasn't been used before will do for the first round
  const [round, setRound] = useState(() => Date.now())
  const [score, setScore] = useState({ right: 0, total: 0 })
  const { data: question, isError, refetch } = useQuery(quizQuery(round))

  if (isError) {
    return (
      <div className={styles.quiz}>
        <p>Ekki tókst að sækja setningu.</p>
        <Button onClick={() => void refetch()}>Reyna aftur</Button>
      </div>
    )
  }
  if (!question) return <Loading>Sæki setningu …</Loading>
  return (
    <div className={styles.quiz}>
      <Question
        key={round}
        question={question}
        score={`${score.right} rétt af ${score.total}`}
        onAnswer={(isRight) =>
          setScore(({ right, total }) => ({ right: right + Number(isRight), total: total + 1 }))
        }
        onNext={() => setRound(round + 1)}
      />
    </div>
  )
}

interface QuestionProps {
  question: QuizQuestion
  score: string
  onAnswer: (isRight: boolean) => void
  onNext: () => void
}

function Question({ question, score, onAnswer, onNext }: QuestionProps) {
  const { sentence, token, answer } = question
  const [given, setGiven] = useState<Case | null>(null)

  const give = (choice: Case) => {
    setGiven(choice)
    onAnswer(choice === answer)
  }
  /** Once an answer has been given, show which one was right, and which one wasn't */
  const verdict = (choice: Case) => {
    if (!given) return undefined
    return choice === answer ? 'right' : choice === given ? 'wrong' : undefined
  }

  return (
    <>
      <h2>Í hvaða falli er merkta orðið?</h2>
      <p className={styles.sentence}>
        {sentence.tokens.map(({ text, spaceBefore }, i) => (
          <span key={i}>
            {spaceBefore && ' '}
            {i === token ? <mark>{text}</mark> : text}
          </span>
        ))}
      </p>
      <div className={styles.answers}>
        {CASE_ORDER.map((choice) => (
          <button
            key={choice}
            type="button"
            disabled={!!given}
            data-verdict={verdict(choice)}
            onClick={() => give(choice)}
          >
            {CASES[choice].label}
            <small>{CASES[choice].cue} …</small>
          </button>
        ))}
      </div>
      {given && (
        <Feedback question={question} isRight={given === answer} score={score} onNext={onNext} />
      )}
    </>
  )
}

interface FeedbackProps {
  question: QuizQuestion
  isRight: boolean
  score: string
  onNext: () => void
}

function Feedback({ question, isRight, score, onNext }: FeedbackProps) {
  const { sentence, token, answer, article } = question
  const [showsDiagram, setShowsDiagram] = useState(false)
  const { dative } = CASES[answer]
  return (
    <div className={styles.feedback} aria-live="polite">
      <p>
        <b>{isRight ? 'Rétt!' : 'Ekki alveg.'}</b> „{sentence.tokens[token]?.text}“ er í {dative}
        {reasonFor(explain(sentence, token), dative)}
      </p>
      <div className={styles.actions}>
        {/* oxlint-disable-next-line jsx-a11y/no-autofocus -- Enter leads to the next question */}
        <Button primary autoFocus onClick={onNext}>
          Næsta setning
        </Button>
        {!showsDiagram && (
          <Button onClick={() => setShowsDiagram(true)}>Sýna byggingu setningarinnar</Button>
        )}
        <Muted as="span">{score}</Muted>
      </div>
      <Muted>
        Úr fréttinni <Link to={articlePath(article.id)}>{article.heading}</Link>,{' '}
        {article.source.name}
      </Muted>
      {showsDiagram && sentence.tree && (
        <div className={styles.diagram}>
          <SentenceStructure sentence={sentence} tree={sentence.tree} />
        </div>
      )}
    </div>
  )
}

/** Continue the sentence "x er í þolfalli" with the explanation, without repeating the case */
function reasonFor(explanation: string, dative: string): string {
  const start = `Stendur í ${dative} `
  if (explanation.startsWith(start)) return ' ' + explanation.slice(start.length)
  return '. ' + explanation
}
