import { entryLinks } from '../src/seo/entry'
import { resolveEnglish } from '../src/english/resolve'
import fs from 'fs'
import { render, resolvePage } from '../src/seo/render'
import { unavailable } from '../src/seo/pages'

const shell = fs.readFileSync('/usr/share/nginx/html/index.html', 'utf8')
const origin = __CID_ORIGIN__

async function json(request, path, args = '') {
  const response = await request.subrequest('/_cid_public/' + path, { method: 'GET', args })
  if (response.status === 404) return null
  if (response.status !== 200) throw new Error('Public API status ' + response.status)
  return JSON.parse(response.responseText)
}

async function html(request) {
  if (request.method !== 'GET' && request.method !== 'HEAD') return request.return(405)
  const english = request.uri.startsWith('/en/')
  const path = english ? request.uri.slice(3) : request.uri
  const args = request.args
  request.headersOut['Content-Type'] = 'text/html; charset=utf-8'
  request.headersOut['Cache-Control'] = 'no-store'
  let current
  async function read(name) {
    if (!current) {
      current = await json(request, 'current')
      if (!/^data-[a-zA-Z0-9_-]+$/.test(current?.data_version) || !/^web-release-[A-Za-z0-9_-]+$/.test(current.release_id))
        throw new Error('Missing release')
    }
    if (name.startsWith('project-reference/')) {
      const id = name.slice('project-reference/'.length)
      const data = await json(request, current.release_id + '/projects/names', 'ids=' + encodeURIComponent(id))
      if (data?.release_id !== current.release_id || data.data_version !== current.data_version)
        throw new Error('Mixed releases')
      return { projects: data.names[id] ? [{ project_id: id, project_name: data.names[id] }] : [] }
    }
    if (name.startsWith('report-projects/')) {
      const id = name.slice('report-projects/'.length)
      const refs = await json(request, current.release_id + '/reports/' + id + '/projects')
      return refs
    }
    if (name.startsWith('research-pages/')) {
      const page = await json(request, current.release_id + '/' + name)
      if (page?.release_id !== current.release_id || page.data_version !== current.data_version)
        throw new Error('Missing or mixed research page')
      return page
    }
    const data = await json(request, current.release_id + (name === 'projects/index'
      ? '/projects/catalog' : '/documents/' + name + '.json'))
    if (!data) return null
    // The names-only reference list has no version field. Its URL is release-pinned.
    const versions = [data, data.meta, data.report].filter(item => item && 'data_version' in item)
    if ((!versions.length && name !== 'projects/references') ||
        versions.some(item => item.data_version !== current.data_version)) throw new Error('Mixed releases')
    return data
  }
  try {
    const page = await (english ? resolveEnglish : resolvePage)(path, args, read)
    const result = render(shell, path, args, origin, page, current, english)
    if (current) request.headersOut['X-CID-Release'] = current.release_id
    if (result.status === 200 && current) {
      const links = entryLinks(path, args, english, current.release_id, __CID_VIEWS__)
      result.html = result.html.replace('</head>', () => links + '</head>')
    }
    if (result.status === 404 || path.startsWith('/admin/')) request.headersOut['X-Robots-Tag'] = 'noindex'
    request.return(result.status, result.html)
  } catch (error) {
    request.error('Public HTML unavailable: ' + error.message)
    request.headersOut['Retry-After'] = '60'
    request.headersOut['X-Robots-Tag'] = 'noindex'
    request.return(503, render(shell, path, {}, origin, { page: unavailable, body: '' }, undefined, english).html)
  }
}

export default { html }
