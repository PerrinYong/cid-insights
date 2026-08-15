/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_CID_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
