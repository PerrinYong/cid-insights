import { aboutEn, aboutZh, blog, directory, github } from '@/content/about'
import { esc, external, paragraph, section } from '@/english/html'

export function aboutPage(english: boolean) {
  const copy = english ? aboutEn : aboutZh
  const links = copy.links.map(item =>
    '<a href="' + (english ? '/en' : '') + esc(encodeURI(item.path)) + '">' + esc(item.label) + '</a>')
  const body = section(copy.value, paragraph(copy.example) + paragraph(copy.follow) + links.join(' · ')) +
    section(copy.source, paragraph(copy.origin) + external(directory, '1c7/chinese-independent-developer') +
      paragraph(copy.method) + paragraph(copy.limits)) +
    section(copy.author, paragraph(copy.name) + paragraph(copy.bio) +
      external(github, 'GitHub · PerrinYong') + ' · ' + external(blog, copy.blogLabel))
  return { page: copy.page, body }
}
