import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { searchQuery } from '@/api/queries'
import type { SearchHit } from '@/api/types'
import { targetPath } from '@/routes'
import { useDebounced } from '@/utils/useDebounced'
import styles from './Search.module.css'

const MIN_LENGTH = 2

/** The button in the header, and the dialog that it opens. "/" and Ctrl+K open it too. */
export function Search() {
  const dialog = useRef<HTMLDialogElement>(null)
  const input = useRef<HTMLInputElement>(null)

  const open = () => {
    if (dialog.current?.open) return
    dialog.current?.showModal()
    input.current?.select()
  }
  const close = () => dialog.current?.close()

  useEffect(() => {
    const onKeyDown = (e: globalThis.KeyboardEvent) => {
      const isTyping = e.target instanceof Element && !!e.target.closest('input,textarea,select')
      if ((e.key === '/' && !isTyping) || (e.key === 'k' && (e.ctrlKey || e.metaKey))) {
        e.preventDefault()
        open()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [])

  return (
    <>
      <button type="button" className={styles.button} onClick={open} aria-label="Leita">
        <svg viewBox="0 0 20 20" aria-hidden="true">
          <circle cx="8.5" cy="8.5" r="5.5" />
          <path d="m13 13 4.5 4.5" />
        </svg>
        <span>Leita að fólki, stöðum, orðum</span>
        <kbd>/</kbd>
      </button>
      {/* A click that reaches the dialog itself is on the backdrop; Esc closes it too */}
      {/* oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions */}
      <dialog
        ref={dialog}
        className={styles.dialog}
        aria-label="Leit"
        onClick={(e) => e.target === e.currentTarget && close()}
      >
        <SearchForm inputRef={input} onDone={close} />
      </dialog>
    </>
  )
}

interface FormProps {
  inputRef: React.RefObject<HTMLInputElement | null>
  /** Called when a result has been chosen */
  onDone: () => void
}

function SearchForm({ inputRef, onDone }: FormProps) {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const [selected, setSelected] = useState(0)
  const query = useDebounced(text.trim(), 220)
  const isActive = query.length >= MIN_LENGTH
  const { data, isError } = useQuery({
    ...searchQuery(query),
    enabled: isActive,
    placeholderData: keepPreviousData,
  })
  const groups = isActive && data ? data : []
  const hits = groups.flatMap((group) => group.hits)

  const onKeyDown = (e: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]
    const hit = hits[selected]
    if (step && hits.length) {
      e.preventDefault()
      setSelected((selected + step + hits.length) % hits.length)
    } else if (e.key === 'Enter' && hit) {
      e.preventDefault()
      onDone()
      void navigate(targetPath(hit.target))
    }
  }

  return (
    <>
      <input
        ref={inputRef}
        type="search"
        className={styles.input}
        value={text}
        placeholder="Nafn, staður, orð eða „forseti Íslands“"
        autoComplete="off"
        spellCheck={false}
        aria-label="Leitarorð"
        onKeyDown={onKeyDown}
        onChange={(e) => {
          setText(e.target.value)
          setSelected(0)
        }}
      />
      {isActive && (
        <div className={styles.results} aria-live="polite">
          {isError && <p>Leitin svaraði ekki. Reyndu aftur.</p>}
          {data && !groups.length && <p>Ekkert fannst fyrir „{query}“.</p>}
          {groups.map((group) => (
            <div key={group.label}>
              <h3>{group.label}</h3>
              {group.hits.map((hit) => (
                <Hit
                  key={targetPath(hit.target)}
                  hit={hit}
                  isSelected={hit === hits[selected]}
                  onClick={onDone}
                />
              ))}
            </div>
          ))}
        </div>
      )}
    </>
  )
}

interface HitProps {
  hit: SearchHit
  isSelected: boolean
  onClick: () => void
}

function Hit({ hit, isSelected, onClick }: HitProps) {
  const link = useRef<HTMLAnchorElement>(null)
  useEffect(() => {
    if (isSelected) link.current?.scrollIntoView({ block: 'nearest' })
  }, [isSelected])
  return (
    <Link ref={link} to={targetPath(hit.target)} data-selected={isSelected} onClick={onClick}>
      {hit.label}
      <span>{hit.detail}</span>
    </Link>
  )
}
