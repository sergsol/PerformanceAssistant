/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string
  readonly VITE_ACCOUNTS?: string
  readonly VITE_BILLING?: string
  readonly VITE_GOOGLE_CLIENT_ID?: string
  readonly VITE_FEEDBACK_URL?: string
  readonly VITE_FEEDBACK_EMAIL?: string
  readonly VITE_ANALYTICS_SRC?: string
  readonly VITE_ANALYTICS_ID?: string
  readonly VITE_ANALYTICS_DOMAINS?: string
  readonly VITE_ANALYTICS_PROVIDER?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
