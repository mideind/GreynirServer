import { Link, useLocation } from 'react-router'
import logo from '@/assets/greynir-logo.svg'
import { ROUTES } from '@/routes'
import { useThemeToggle } from '@/utils/useTheme'
import styles from './Header.module.css'
import { Search } from './Search'

interface MenuItem {
  label: string
  to: string
  /** The beginnings of the addresses that belong to this part of the site */
  covers: string[]
}

const MENU: MenuItem[] = [
  { label: 'Fréttir', to: ROUTES.feed, covers: ['/frett/'] },
  {
    label: 'Fólk, staðir og orð',
    to: ROUTES.overview,
    covers: ['/folk/', '/stadur/', '/heiti/', '/ord/'],
  },
  { label: 'Trjágreining', to: ROUTES.analysis, covers: [] },
  { label: 'Um', to: ROUTES.about, covers: [] },
]

const isCurrent = ({ to, covers }: MenuItem, pathname: string) =>
  pathname === to || covers.some((start) => pathname.startsWith(start))

function ThemeToggle() {
  return (
    <button
      type="button"
      className={styles.theme}
      onClick={useThemeToggle()}
      aria-label="Skipta milli ljóss og dökks útlits"
    >
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <circle cx="10" cy="10" r="7" />
        <path d="M10 3a7 7 0 0 1 0 14z" fill="currentColor" stroke="none" />
      </svg>
    </button>
  )
}

export function Header() {
  const { pathname } = useLocation()
  return (
    <header className={styles.header}>
      <Link to={ROUTES.feed} className={styles.brand}>
        <img src={logo} alt="Greynir, forsíða" />
      </Link>
      <nav className={styles.menu} aria-label="Aðalvalmynd">
        {MENU.map((item) => (
          <Link
            key={item.to}
            to={item.to}
            aria-current={isCurrent(item, pathname) ? 'page' : undefined}
          >
            {item.label}
          </Link>
        ))}
      </nav>
      <Search />
      <ThemeToggle />
    </header>
  )
}
