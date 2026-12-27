/// <reference types="vite/client" />

declare const __CID_FORMAMI__: {
  environment: 'staging' | 'production'
  websiteId: string
  version: string
} | null

interface ImportMetaEnv {
  readonly VITE_CID_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
