import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

const basePath = process.env.VITE_BASE_PATH?.trim() || '/'
if (!basePath.startsWith('/') || !basePath.endsWith('/')) {
  throw new Error('VITE_BASE_PATH must start and end with "/".')
}

function resolvePort(variableName: string, fallback: number): number {
  const port = Number(process.env[variableName] ?? fallback)
  if (!Number.isInteger(port) || port < 1 || port > 65_535) {
    throw new Error(`${variableName} must be an integer between 1 and 65535.`)
  }
  return port
}

export default defineConfig({
  base: basePath,
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: resolvePort('CID_WEB_DEV_PORT', 43_172),
  },
  preview: {
    port: resolvePort('CID_WEB_PREVIEW_PORT', 43_173),
  },
  build: {
    // The HTML renderer needs the actual hashed route files only in API-backed builds.
    manifest: Boolean(process.env.VITE_CID_API_BASE_URL),
    sourcemap: true,
    chunkSizeWarningLimit: 850,
  },
  test: {
    exclude: ['e2e/**', 'node_modules/**', 'dist/**'],
  },
})
