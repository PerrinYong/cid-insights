import { describe, expect, it } from 'vitest'

import { serializeCsv } from './csv'

describe('serializeCsv', () => {
  it('preserves column order and escapes spreadsheet-sensitive punctuation', () => {
    const csv = serializeCsv(
      [
        { key: 'name', label: '项目名称' },
        { key: 'summary', label: '项目说明' },
        { key: 'count', label: '数量' },
      ],
      [
        {
          name: '示例,项目',
          summary: '支持 "CSV"\n与中文内容',
          count: 2,
        },
      ],
    )

    expect(csv).toBe(
      '项目名称,项目说明,数量\r\n"示例,项目","支持 ""CSV""\n与中文内容",2\r\n',
    )
  })

  it('renders nullish values as empty cells', () => {
    expect(
      serializeCsv(
        [
          { key: 'known', label: '已知' },
          { key: 'unknown', label: '未知' },
        ],
        [{ known: false, unknown: null }],
      ),
    ).toBe('已知,未知\r\nfalse,\r\n')
  })

  it('neutralizes spreadsheet formulas from public source text', () => {
    expect(
      serializeCsv(
        [{ key: 'name', label: '项目名称' }],
        [
          { name: '=HYPERLINK("https://example.com")' },
          { name: '+SUM(1,1)' },
        ],
      ),
    ).toBe(
      '项目名称\r\n"\'=HYPERLINK(""https://example.com"")"\r\n"\'+SUM(1,1)"\r\n',
    )
  })
})
