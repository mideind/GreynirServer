import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { MAX_ANALYSIS_LENGTH, analyse } from '@/api/queries'
import { Reader } from '@/components/reader/Reader'
import { Button } from '@/components/ui/Button'
import { Muted } from '@/components/ui/Muted'
import styles from './TextAnalysis.module.css'

const INITIAL_TEXT = 'Kötturinn sem ég sá í gær vildi ekki borða fiskinn.'
const EXAMPLES = [
  'Hesturinn beit gras í haganum.',
  'Mér líkar þessi bók en systur minni leiddist hún.',
  'Forsætisráðherra sagði að vextir myndu lækka á næsta ári.',
]

/** Type in a text and see its structure */
export function TextAnalysis() {
  const [text, setText] = useState(INITIAL_TEXT)
  const { mutate, data, isPending, isError, submittedAt } = useMutation({
    mutationFn: analyse,
    onSuccess: () => window.scrollTo({ top: 0 }),
  })
  const run = (input: string) => {
    if (!isPending && input.trim()) mutate(input)
  }
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    run(text)
  }

  return (
    <>
      <form className={styles.form} onSubmit={onSubmit}>
        <label htmlFor="inntak">
          Skrifaðu eða límdu inn íslenskan texta. Greynir sýnir hvernig hver setning er byggð og
          hvað hvert orð gerir í henni.
        </label>
        <textarea
          id="inntak"
          rows={4}
          maxLength={MAX_ANALYSIS_LENGTH}
          lang="is"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <Button primary type="submit">
          Greina textann
        </Button>
        <div className={styles.examples}>
          <Muted>Eða prófaðu:</Muted>
          <ul>
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => {
                    setText(example)
                    run(example)
                  }}
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </div>
      </form>
      <p className={styles.status} role="status">
        {isPending && 'Greini textann. Langar setningar geta tekið nokkrar sekúndur.'}
        {isError && 'Ekki tókst að greina textann. Reyndu aftur eða styttu hann.'}
      </p>
      {data && (
        <Reader
          key={submittedAt}
          document={data}
          initialSentence={data.paragraphs.flat().find((sentence) => sentence.tree)}
          initialStructure="tree"
          aside={
            <p className={styles.hint}>
              Smelltu á orð til að sjá orðflokk, beygingu og hlutverk þess í setningunni.
            </p>
          }
        />
      )}
    </>
  )
}
