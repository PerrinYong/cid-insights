export type CsvValue = string | number | boolean | null | undefined

export interface CsvColumn {
  key: string
  label: string
}

export type CsvRow = Record<string, CsvValue>

function escapeCsvValue(value: CsvValue): string {
  if (value === null || value === undefined) return ''

  const rawText = String(value)
  const text =
    typeof value === 'string' && /^[=+\-@\t\r]/.test(rawText)
      ? `'${rawText}`
      : rawText
  if (!/[",\r\n]/.test(text)) return text
  return `"${text.replaceAll('"', '""')}"`
}

export function serializeCsv(columns: CsvColumn[], rows: CsvRow[]): string {
  const lines = [
    columns.map((column) => escapeCsvValue(column.label)).join(','),
    ...rows.map((row) =>
      columns.map((column) => escapeCsvValue(row[column.key])).join(','),
    ),
  ]
  return `${lines.join('\r\n')}\r\n`
}

export function downloadCsv(
  filename: string,
  columns: CsvColumn[],
  rows: CsvRow[],
): void {
  const blob = new Blob([`\ufeff${serializeCsv(columns, rows)}`], {
    type: 'text/csv;charset=utf-8',
  })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}
