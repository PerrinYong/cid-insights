import { copyFile, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const outputDirectory = fileURLToPath(new URL('../dist/', import.meta.url))
const indexPath = fileURLToPath(new URL('../dist/index.html', import.meta.url))
const fallbackPath = fileURLToPath(new URL('../dist/404.html', import.meta.url))
const noJekyllPath = fileURLToPath(new URL('../dist/.nojekyll', import.meta.url))

await copyFile(indexPath, fallbackPath)
await writeFile(noJekyllPath, '')

process.stdout.write(`Prepared GitHub Pages artifact: ${outputDirectory}\n`)
