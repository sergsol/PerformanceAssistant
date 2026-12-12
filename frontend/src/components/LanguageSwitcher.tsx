import { LANGUAGES, isLang, useI18n } from '../i18n'

export default function LanguageSwitcher() {
  const { lang, setLang, t } = useI18n()
  return (
    <select
      aria-label={t('lang.label')}
      data-testid="lang-switcher"
      value={lang}
      onChange={e => { if (isLang(e.target.value)) setLang(e.target.value) }}
      className="ml-auto border border-slate-300 rounded-md bg-white px-2 py-1 text-sm text-slate-700"
    >
      {LANGUAGES.map(l => <option key={l.code} value={l.code} lang={l.code}>{l.name}</option>)}
    </select>
  )
}
