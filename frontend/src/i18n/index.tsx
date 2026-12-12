import { createContext, useContext, useEffect, useMemo, useState, ReactNode } from 'react'
import en from './locales/en.json'
import pl from './locales/pl.json'
import de from './locales/de.json'
import uk from './locales/uk.json'
import ru from './locales/ru.json'

export const LANGUAGES = [
  { code: 'en', name: 'English' },
  { code: 'pl', name: 'Polski' },
  { code: 'uk', name: 'Українська' },
  { code: 'de', name: 'Deutsch' },
  { code: 'ru', name: 'Русский' },
] as const

export type Lang = (typeof LANGUAGES)[number]['code']
export type MessageKey = keyof typeof en

const MESSAGES: Record<Lang, Record<string, string>> = { en, pl, uk, de, ru }
const STORAGE_KEY = 'pa.lang'

export function isLang(v: unknown): v is Lang {
  return typeof v === 'string' && LANGUAGES.some(l => l.code === v)
}

/** Pick the starting language: ?lang= > this tab's earlier choice > browser language > English. */
export function detectLang(): Lang {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('lang')
    if (isLang(fromUrl)) return fromUrl
  } catch { /* ignore */ }
  try {
    const saved = sessionStorage.getItem(STORAGE_KEY)
    if (isLang(saved)) return saved
  } catch { /* storage unavailable */ }
  for (const tag of navigator.languages ?? [navigator.language]) {
    const base = tag?.toLowerCase().split('-')[0]
    if (isLang(base)) return base
  }
  return 'en'
}

export function translate(lang: Lang, key: MessageKey, vars?: Record<string, string | number>): string {
  const template = MESSAGES[lang][key] ?? en[key] ?? key
  return vars ? template.replace(/\{(\w+)\}/g, (m, name) => (name in vars ? String(vars[name]) : m)) : template
}

interface Ctx {
  lang: Lang
  setLang: (l: Lang) => void
  t: (key: MessageKey, vars?: Record<string, string | number>) => string
  /** Like `t`, but substitutes React nodes (e.g. a bold role title) for {placeholders}. */
  tNode: (key: MessageKey, nodes: Record<string, ReactNode>) => ReactNode[]
  /** Localized level title for a scorecard key, e.g. "senior_qa". Falls back to `fallback`. */
  levelTitle: (key: string, fallback: string) => string
}

const Context = createContext<Ctx>({
  lang: 'en',
  setLang: () => {},
  t: (k, v) => translate('en', k, v),
  tNode: (k) => [translate('en', k)],
  levelTitle: (_k, f) => f,
})
export const useI18n = () => useContext(Context)

// Only the language code is remembered, and only for this browser tab (sessionStorage):
// no cookies, nothing sent to the server except the code with an assessment request.
export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setState] = useState<Lang>(detectLang)

  useEffect(() => { document.documentElement.lang = lang }, [lang])

  const value = useMemo<Ctx>(() => ({
    lang,
    setLang: (l) => {
      setState(l)
      try { sessionStorage.setItem(STORAGE_KEY, l) } catch { /* keep in memory only */ }
    },
    t: (key, vars) => translate(lang, key, vars),
    tNode: (key, nodes) => {
      const parts = translate(lang, key).split(/(\{\w+\})/g)
      return parts.map((p, i) => {
        const m = /^\{(\w+)\}$/.exec(p)
        return m && m[1] in nodes ? <span key={i}>{nodes[m[1]]}</span> : p
      })
    },
    levelTitle: (key, fallback) => {
      const k = `level.${key}` as MessageKey
      return k in en ? translate(lang, k) : fallback
    },
  }), [lang])

  return <Context.Provider value={value}>{children}</Context.Provider>
}
