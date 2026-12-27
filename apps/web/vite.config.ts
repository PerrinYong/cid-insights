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

export default defineConfig(({ mode }) => {
  const staging = mode === 'formami-staging'
  const production = mode === 'formami-production'
  const offline = mode === 'formami-offline'
  const enabled = staging || production || offline
  const environment = production ? 'production' : 'staging'
  const websiteId = production ? process.env.CID_FORMAMI_PRODUCTION_ID : process.env.CID_FORMAMI_STAGING_ID
  const version = process.env.CID_FORMAMI_VERSION
  const stagingId = 'fa95416d-6933-4f64-8e59-3212b4a01cf0'
  const productionId = '18cddd3b-a9ca-4d27-bb8b-73ec0817b8ae'
  if (enabled && (!websiteId || !version || !/^[a-f0-9]{7,40}$/.test(version)
      || (staging && websiteId !== stagingId)
      || (production && (websiteId !== productionId || process.env.VITE_CID_API_BASE_URL !== 'https://cidinsight.cn'))
      || (offline && [stagingId, productionId].includes(websiteId)))) {
    throw new Error('Formami requires the matching Website, origin and revision.')
  }
  return {
    define: {
      __CID_FORMAMI__: JSON.stringify(enabled ? { websiteId, version, environment } : null),
    },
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
      outDir: enabled ? 'node_modules/.tmp/' + mode : 'dist',
      // The HTML renderer needs the actual hashed route files only in API-backed builds.
      manifest: Boolean(process.env.VITE_CID_API_BASE_URL),
      sourcemap: true,
      chunkSizeWarningLimit: 850,
    },
    test: {
      exclude: ['e2e/**', 'node_modules/**', 'dist/**'],
    },
  }
})
