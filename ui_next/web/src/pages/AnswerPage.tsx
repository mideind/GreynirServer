import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useLocation, useSearchParams } from 'react-router'
import { ApiError } from '@/api/client'
import { answerQuery } from '@/api/queries'
import { AnswerView } from '@/components/answer/AnswerView'
import { Button } from '@/components/ui/Button'
import { Loading } from '@/components/ui/Loading'
import { PageHeading } from '@/components/ui/PageHeading'
import { isAsked, questionFrom } from '@/routes'
import { NotFoundPage } from './ErrorPage'

/** A question and its answer. The key gives each question a fresh start. */
export function AnswerPage() {
  const [params] = useSearchParams()
  const { state } = useLocation()
  const question = questionFrom(params)
  if (!question) return <NotFoundPage />
  return <Question key={question} question={question} isAskedAlready={isAsked(state)} />
}

interface Props {
  question: string
  /** False if the user followed a link here and has not asked for an answer */
  isAskedAlready: boolean
}

function Question({ question, isAskedAlready }: Props) {
  const [isWanted, setIsWanted] = useState(isAskedAlready)
  const { data, error, isFetching, refetch } = useQuery({
    ...answerQuery(question),
    enabled: isWanted,
  })
  return (
    <>
      <PageHeading>{data?.question ?? question}</PageHeading>
      {data?.answer && <AnswerView answer={data.answer} />}
      {data && !data.answer && (
        <p>Greynir fann ekkert svar við þessu. Prófaðu að orða spurninguna öðruvísi.</p>
      )}
      {isFetching && <Loading>Leita að svari …</Loading>}
      {error && !isFetching && <Failure error={error} onRetry={() => void refetch()} />}
      {!isWanted && !data && (
        <Button primary onClick={() => setIsWanted(true)}>
          Fá svar
        </Button>
      )}
    </>
  )
}

function Failure({ error, onRetry }: { error: Error; onRetry: () => void }) {
  if (error instanceof ApiError && error.status === 429)
    return <p>Hámarksfjölda spurninga á sólarhring er náð. Reyndu aftur á morgun.</p>
  if (error instanceof ApiError && error.status === 400)
    return <p>Spurningin er of löng. Prófaðu að stytta hana.</p>
  return (
    <>
      <p>Ekki tókst að sækja svar.</p>
      <p>
        <Button onClick={onRetry}>Reyna aftur</Button>
      </p>
    </>
  )
}
