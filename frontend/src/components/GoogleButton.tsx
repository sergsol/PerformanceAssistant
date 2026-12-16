import { useEffect, useRef } from 'react'
import { GOOGLE_CLIENT_ID } from '../api/auth'

interface GoogleId {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void
  renderButton: (el: HTMLElement, o: Record<string, unknown>) => void
}
declare global {
  interface Window { google?: { accounts: { id: GoogleId } } }
}

const SRC = 'https://accounts.google.com/gsi/client'

// Loads Google Identity Services on demand; nothing is loaded for visitors who never open sign-in.
export default function GoogleButton({ onCredential }: { onCredential: (idToken: string) => void }) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return
    const render = () => {
      if (!window.google || !ref.current) return
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: (r) => onCredential(r.credential),
      })
      window.google.accounts.id.renderButton(ref.current, { theme: 'outline', size: 'large', text: 'continue_with', shape: 'rectangular', logo_alignment: 'left' })
    }
    if (window.google) { render(); return }
    const script = document.createElement('script')
    script.src = SRC
    script.async = true
    script.onload = render
    document.head.appendChild(script)
  }, [onCredential])

  if (!GOOGLE_CLIENT_ID) return null
  return <div ref={ref} data-testid="google-button" className="flex justify-center min-h-[44px] max-w-full overflow-hidden" />
}
