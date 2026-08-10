import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDirectory = path.dirname(fileURLToPath(import.meta.url))
const webRoot = path.resolve(scriptDirectory, '..')
const repositoryRoot = path.resolve(webRoot, '..', '..')
const publicDataRoot = path.join(webRoot, 'public', 'data')
const previewRoot = path.join(repositoryRoot, 'docs', 'assets', 'product-preview')
const expectedFileNames = [
  'overview.png',
  'projects.png',
  'project-detail.png',
]

async function readJson(filePath) {
  return JSON.parse(await readFile(filePath, 'utf8'))
}

function pngDimensions(content, fileName) {
  const signature = content.subarray(0, 8).toString('hex')
  const chunkType = content.subarray(12, 16).toString('ascii')
  if (signature !== '89504e470d0a1a0a' || chunkType !== 'IHDR') {
    throw new Error(`${fileName} is not a valid PNG with an IHDR header.`)
  }
  return {
    width: content.readUInt32BE(16),
    height: content.readUInt32BE(20),
  }
}

const pointer = await readJson(path.join(publicDataRoot, 'current.json'))
const currentDataRoot = path.join(publicDataRoot, pointer.data_version)
const [overview, manifest] = await Promise.all([
  readJson(path.join(currentDataRoot, 'overview.json')),
  readJson(path.join(previewRoot, 'manifest.json')),
])

const failures = []
if (manifest.schema_version !== '1.0') {
  failures.push(`Unsupported preview manifest schema: ${manifest.schema_version}`)
}
if (manifest.data_version !== pointer.data_version) {
  failures.push(
    `Preview data version ${manifest.data_version} differs from current ${pointer.data_version}.`,
  )
}
if (manifest.source_revision !== overview.meta.source_revision) {
  failures.push('Preview source revision differs from the current overview.')
}
if (manifest.data_generated_at !== overview.meta.generated_at) {
  failures.push('Preview generated-at value differs from the current overview.')
}
if (
  manifest.viewport?.width !== 1440 ||
  manifest.viewport?.height !== 900 ||
  manifest.viewport?.device_scale_factor !== 1
) {
  failures.push('Product previews must use the fixed 1440 × 900, 1x viewport.')
}

const previewDetail = manifest.preview_project?.project_id
  ? await readJson(
      path.join(
        currentDataRoot,
        'projects',
        `${manifest.preview_project.project_id}.json`,
      ),
    ).catch(() => undefined)
  : undefined
const previewProject = previewDetail?.project
if (!previewProject || previewProject.analysis_status !== 'approved') {
  failures.push('Preview project is absent or no longer has an approved analysis.')
} else if (
  previewProject.project_name !== manifest.preview_project.project_name ||
  previewProject.analysis_run?.agent !== manifest.preview_project.analysis_agent ||
  previewProject.analysis_run?.model !== manifest.preview_project.analysis_model
) {
  failures.push('Preview project provenance differs from the current project detail.')
}

const declaredFiles = new Map(
  manifest.files?.map((file) => [file.file_name, file]) ?? [],
)
if (
  declaredFiles.size !== expectedFileNames.length ||
  expectedFileNames.some((fileName) => !declaredFiles.has(fileName))
) {
  failures.push('Preview manifest must declare exactly the three README images.')
}

for (const fileName of expectedFileNames) {
  const declaredFile = declaredFiles.get(fileName)
  if (!declaredFile) continue
  try {
    const content = await readFile(path.join(previewRoot, fileName))
    const digest = createHash('sha256').update(content).digest('hex')
    if (declaredFile.byte_count !== content.byteLength) {
      failures.push(`${fileName} byte count differs from the preview manifest.`)
    }
    if (declaredFile.sha256 !== digest) {
      failures.push(`${fileName} SHA-256 differs from the preview manifest.`)
    }
    const dimensions = pngDimensions(content, fileName)
    if (
      dimensions.width !== manifest.viewport.width ||
      dimensions.height !== manifest.viewport.height
    ) {
      failures.push(`${fileName} dimensions differ from the fixed viewport.`)
    }
  } catch (error) {
    failures.push(error instanceof Error ? error.message : String(error))
  }
}

if (failures.length > 0) {
  throw new Error(
    `Product preview verification failed:\n- ${failures.join('\n- ')}\nRun "npm --prefix apps/web run capture:previews" from the repository root.`,
  )
}

console.log(
  `Verified product previews for ${manifest.data_version} using ${manifest.preview_project.project_name}.`,
)
