// Bundle the public page renderer for the QuickJS module in the existing Web image.
import { build } from 'vite'
import { resolve } from 'node:path'
import { readFile, writeFile } from 'node:fs/promises'

const origin = process.env.VITE_CID_API_BASE_URL?.replace(/\/+$/, '')
if (!origin || new URL(origin).origin !== origin || !/^https?:\/\//.test(origin)) {
  throw new Error('HTML rendering requires the same public origin as the Web build')
}
await writeFile('dist/robots.txt', 'User-agent: *\nAllow: /\n\nSitemap: ' + origin + '/sitemap.xml\n')
// Follow static imports only. Dynamic chunks (in particular ECharts) stay on demand.
const manifest = JSON.parse(await readFile('dist/.vite/manifest.json', 'utf8'))
const views = {}
for (const key of Object.keys(manifest)) {
  const view = key.match(/^src\/views\/(\w+)View\.vue$/)?.[1]
  if (!view || view.startsWith('Admin')) continue
  const files = new Set()
  const visited = new Set()
  function visit(name) {
    if (visited.has(name)) return
    visited.add(name)
    const chunk = manifest[name]
    if (chunk.isEntry) return
    files.add(chunk.file)
    for (const css of chunk.css ?? []) files.add(css)
    for (const child of chunk.imports ?? []) visit(child)
  }
  visit(key)
  views[view] = [...files]
}
for (const view of ['Projects', 'Project', 'Insights', 'Trends', 'Reports', 'MacroReport', 'English']) {
  if (!views[view]) throw new Error('Missing route assets for ' + view)
}
await build({
  configFile: false,
  publicDir: false,
  resolve: { alias: { '@': resolve('src') } },
  define: { __CID_VIEWS__: JSON.stringify(views), __CID_ORIGIN__: JSON.stringify(origin) },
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
    // QuickJS loads one module. Only the browser should split off route-specific translations.
    rollupOptions: { external: ['fs'], output: { inlineDynamicImports: true } },
  },
})
