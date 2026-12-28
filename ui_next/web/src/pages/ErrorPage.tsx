import { Link, useRouteError } from 'react-router'
import { ApiError } from '@/api/client'
import { Button } from '@/components/ui/Button'
import { PageHeading } from '@/components/ui/PageHeading'
import { ROUTES } from '@/routes'

export function NotFoundPage() {
  return (
    <>
      <PageHeading>Síðan fannst ekki</PageHeading>
      <p>
        Fréttin gæti hafa verið fjarlægð. <Link to={ROUTES.feed}>Skoða nýjustu fréttir</Link>
      </p>
    </>
  )
}

/** Shown in place of a page that could not be drawn */
export function ErrorPage() {
  const error = useRouteError()
  if (error instanceof ApiError && error.status === 404) return <NotFoundPage />
  return (
    <>
      <PageHeading>Ekki tókst að sækja síðuna</PageHeading>
      <p>Þjónninn svaraði ekki eins og til stóð. Oftast dugar að reyna aftur.</p>
      <p>
        <Button onClick={() => window.location.reload()}>Reyna aftur</Button>
      </p>
    </>
  )
}
