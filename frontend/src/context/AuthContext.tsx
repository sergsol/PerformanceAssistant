import { createContext, useCallback, useContext, useEffect, useMemo, useState, ReactNode } from 'react'
import * as auth from '../api/auth'

interface AuthState {
  user: auth.SessionUser | null
  accessToken: string | null
  loading: boolean
  setSession: (s: auth.SessionResponse) => void
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

// Only people who signed in before ever trigger a session lookup. Visitors without an account
// make no account requests at all. The marker holds no data (see the Privacy page).
const HINT = 'pa_signed_in'
const hasHint = () => localStorage.getItem(HINT) === '1'

// The access token stays in memory only; a page reload restores it from the refresh cookie.
export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSessionState] = useState<auth.SessionResponse | null>(null)
  const [loading, setLoading] = useState(auth.ACCOUNTS_ENABLED && hasHint())

  useEffect(() => {
    if (!auth.ACCOUNTS_ENABLED || !hasHint()) return
    auth.refreshSession()
      .then(setSessionState)
      .catch(() => { localStorage.removeItem(HINT); setSessionState(null) })
      .finally(() => setLoading(false))
  }, [])

  const signOut = useCallback(async () => {
    try { await auth.signOutRequest() } finally { localStorage.removeItem(HINT); setSessionState(null) }
  }, [])

  const value = useMemo<AuthState>(() => ({
    user: session?.user ?? null,
    accessToken: session?.access_token ?? null,
    loading,
    setSession: (s) => { localStorage.setItem(HINT, '1'); setSessionState(s) },
    signOut,
  }), [session, loading, signOut])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
