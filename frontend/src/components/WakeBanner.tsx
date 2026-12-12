import { useEffect, useState } from 'react'
import { API_BASE } from '../api/client'

type State = 'checking' | 'waking' | 'ready'

// Free hosting puts the API to sleep after ~15 min idle; the first request then takes
// up to ~60 s. Ping /api/health on load and, if it is slow, show a friendly notice
// instead of leaving people staring at a form that will fail.
export default function WakeBanner() {
  const [state, setState] = useState<State>('checking')
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    let cancelled = false
    const timer = setTimeout(() => { if (!cancelled) setState(s => (s === 'checking' ? 'waking' : s)) }, 1500)

    async function poll() {
      for (let i = 0; i < 40 && !cancelled; i++) {
        try {
          const res = await fetch(`${API_BASE}/api/health`, { cache: 'no-store' })
          if (res.ok) { if (!cancelled) setState('ready'); return }
        } catch { /* server still booting */ }
        await new Promise(r => setTimeout(r, 3000))
      }
      if (!cancelled) setState('ready') // give up quietly; the form shows real errors
    }
    poll()
    return () => { cancelled = true; clearTimeout(timer) }
  }, [])

  useEffect(() => {
    if (state !== 'waking') return
    const t = setInterval(() => setSeconds(s => s + 1), 1000)
    return () => clearInterval(t)
  }, [state])

  if (state !== 'waking') return null
  return (
    <div role="status" data-testid="wake-banner"
      className="bg-amber-50 border-b border-amber-200 text-amber-900 text-sm">
      <div className="max-w-3xl mx-auto px-4 py-3 flex items-center gap-3">
        <span className="inline-block w-4 h-4 rounded-full border-2 border-amber-600 border-t-transparent animate-spin" />
        <span>
          The server is waking up after a quiet period (free hosting) — this takes up to a minute.
          You can start filling in the form meanwhile. <span className="text-amber-700">{seconds}s</span>
        </span>
      </div>
    </div>
  )
}
