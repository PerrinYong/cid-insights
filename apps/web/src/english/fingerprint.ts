// Detect changed editorial text, including non-BMP characters, in both runtimes.
export function fingerprint(source: string) {
  let value = 0
  for (const char of source) value = (value * 31 + char.codePointAt(0)!) >>> 0
  return value
}
