import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { searchQuery } from '@/api/queries'
import type { SearchHit } from '@/api/types'
import { looksLikeQuestion } from '@/grammar/question'
import { ASKED, answerPath, targetPath } from '@/routes'
import { useDebounced } from '@/utils/useDebounced'
import styles from './Search.module.css'

const MIN_LENGTH = 2

/** A line to choose in the dialog */
interface Option {
  to: string
  label: string
  detail: string
  /** Goes with the navigation, see ASKED */
  state?: typeof ASKED
}

const hitOption = ({ label, detail, target }: SearchHit): Option => ({
  to: targetPath(target),
  label,
  detail,
})

const questionOption = (question: string): Option => ({
  to: answerPath(question),
  label: `Spyrja Greyni: „${question}“`,
  detail: '',
  state: ASKED,
})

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
        <span>Leita eða spyrja</span>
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
  const question = looksLikeQuestion(text) ? questionOption(text.trim()) : null
  const groups = (isActive && data ? data : []).map(({ label, hits }) => ({
    label,
    options: hits.map(hitOption),
  }))
  const options = [...(question ? [question] : []), ...groups.flatMap((group) => group.options)]

  const onKeyDown = (e: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]
    const option = options[selected]
    if (step && options.length) {
      e.preventDefault()
      setSelected((selected + step + options.length) % options.length)
    } else if (e.key === 'Enter' && option) {
      e.preventDefault()
      onDone()
      void navigate(option.to, { state: option.state })
    }
  }

  return (
    <>
      <input
        ref={inputRef}
        type="search"
        className={styles.input}
        value={text}
        placeholder="Nafn, staður, orð eða spurning"
        autoComplete="off"
        spellCheck={false}
        aria-label="Leitarorð eða spurning"
        onKeyDown={onKeyDown}
        onChange={(e) => {
          setText(e.target.value)
          setSelected(0)
        }}
      />
      {(isActive || question) && (
        <div className={styles.results} aria-live="polite">
          {question && (
            <OptionLink
              option={question}
              isSelected={question === options[selected]}
              onClick={onDone}
            />
          )}
          {isError && <p>Leitin svaraði ekki. Reyndu aftur.</p>}
          {data && !options.length && <p>Ekkert fannst fyrir „{query}“.</p>}
          {groups.map((group) => (
            <div key={group.label}>
              <h3>{group.label}</h3>
              {group.options.map((option) => (
                <OptionLink
                  key={option.to}
                  option={option}
                  isSelected={option === options[selected]}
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

interface OptionLinkProps {
  option: Option
  isSelected: boolean
  onClick: () => void
}

function OptionLink({ option, isSelected, onClick }: OptionLinkProps) {
  const link = useRef<HTMLAnchorElement>(null)
  useEffect(() => {
    if (isSelected) link.current?.scrollIntoView({ block: 'nearest' })
  }, [isSelected])
  return (
    <Link
      ref={link}
      to={option.to}
      state={option.state}
      data-selected={isSelected}
      onClick={onClick}
    >
      {option.label}
      {option.detail && <span>{option.detail}</span>}
    </Link>
  )
}
