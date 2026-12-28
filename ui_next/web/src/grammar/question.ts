/* Telling questions from search words */

const QUESTION_WORDS =
  /^((af|frá|til|í|á|með|um|við|úr|að|hjá|fyrir) )?(hver|hverjir|hverjar|hvern|hverja|hverjum|hverri|hverrar|hvers|hverra|hvað|hvaða|hverju|hvar|hvert|hvaðan|hvenær|hvernig|hversu|hve|hvort|hvor|hví) \S/i

/** Verbs that begin a question. They are also words to look up, so more must follow them. */
const QUESTION_VERBS =
  /^(er|eru|var|voru|verður|verða|hefur|hafa|getur|geta|má|á|þarf|segðu|sýndu) \S+ \S/i

/** Whether a text is probably meant as a question. It need not be complete or correct. */
export function looksLikeQuestion(text: string): boolean {
  const trimmed = text.trim()
  if (!trimmed.includes(' ')) return false
  return trimmed.endsWith('?') || QUESTION_WORDS.test(trimmed) || QUESTION_VERBS.test(trimmed)
}
