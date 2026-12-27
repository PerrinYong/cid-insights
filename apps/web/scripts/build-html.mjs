// Bundle the public page renderer for the QuickJS module in the existing Web image.
import { build } from 'vite'
import { resolve } from 'node:path'
import { writeFile } from 'node:fs/promises'

const origin = process.env.VITE_CID_API_BASE_URL?.replace(/\/+$/, '')
if (!origin || new URL(origin).origin !== origin || !/^https?:\/\//.test(origin)) {
  throw new Error('HTML rendering requires the same public origin as the Web build')
}
await writeFile('dist/robots.txt', 'User-agent: *\nAllow: /\n\nSitemap: ' + origin + '/sitemap.xml\n')
await build({
  configFile: false,
  publicDir: false,
  resolve: { alias: { '@': resolve('src') } },
  define: { __CID_ORIGIN__: JSON.stringify(origin) },
  plugins: [{
    name: 'static-labels',
    // The server only reads the label tables. It has no reactive Vue component tree.
    resolveId(id) { if (id === 'vue') return '\0static-labels' },
    load(id) { if (id === '\0static-labels') return 'export const reactive = value => value' },
  }],
  build: {
    outDir: process.env.CID_HTML_OUT || 'node_modules/.tmp/cid-html',
    target: 'es2020',
    lib: { entry: 'scripts/nginx-html.js', formats: ['es'], fileName: () => 'pages.js' },
    rollupOptions: { external: ['fs'] },
  },
})
