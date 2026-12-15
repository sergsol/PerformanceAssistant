import { API_BASE, ApiError } from './client'

export interface SessionUser {
  email: string
  plan: string
}
export interface SessionResponse {
  access_token: string
  user: SessionUser
}

// Sign-in is optional and only shown when the build sets VITE_ACCOUNTS=true.
export const ACCOUNTS_ENABLED = import.meta.env.VITE_ACCOUNTS === 'true'
export const GOOGLE_CLIENT_ID: string = import.meta.env.VITE_GOOGLE_CLIENT_ID ?? ''

// The refresh token lives in an HttpOnly cookie, so these calls send credentials.
async function authFetch<T>(path: string, body?: unknown, token?: string): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method: body === undefined && path === '/api/me' ? 'GET' : 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, "Can't reach the server. It may be waking up. Please try again in a minute.")
  }
  if (!res.ok) {
    let detail = 'Something went wrong. Please try again.'
    try {
      const j = await res.json()
      if (typeof j.detail === 'string') detail = j.detail
    } catch { /* keep default */ }
    throw new ApiError(res.status, detail)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

export const requestMagicLink = (email: string) =>
  authFetch<{ status: string }>('/api/auth/magic/request', { email })
export const verifyMagicLink = (token: string) =>
  authFetch<SessionResponse>('/api/auth/magic/verify', { token })
export const signInWithGoogle = (idToken: string) =>
  authFetch<SessionResponse>('/api/auth/google', { id_token: idToken })
export const refreshSession = () => authFetch<SessionResponse>('/api/auth/refresh', {})
export const signOutRequest = () => authFetch<void>('/api/auth/logout', {})
