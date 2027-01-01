import { Suspense } from 'react'
import { Link, Outlet, ScrollRestoration, useLocation } from 'react-router'
import { Loading } from '@/components/ui/Loading'
import { ROUTES } from '@/routes'
import { Header } from './Header'
import styles from './Layout.module.css'

export function Layout() {
  const { pathname } = useLocation()
  return (
    <>
      <a className={styles.skip} href="#efni">
        Beint í efni
      </a>
      <Header />
      <main id="efni" className={styles.main}>
        {/* A new page shows at once that it is on its way, rather than leaving the old one up */}
        <Suspense key={pathname} fallback={<Loading />}>
          <Outlet />
        </Suspense>
      </main>
      <footer className={styles.footer}>
        <p>
          Greynir les íslenska fréttavefi, greinir hverja setningu málfræðilega og man hverjir og
          hvað koma þar fyrir. <Link to={ROUTES.about}>©&nbsp;Miðeind&nbsp;ehf.</Link>
        </p>
      </footer>
      <ScrollRestoration />
    </>
  )
}
