import { labelDimensionValue } from '@/taxonomy/labels'

const machineIdentifierPattern = /^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$/i

export function formatReaderText(value: string): string {
  const trimmedValue = value.trim()
  if (!machineIdentifierPattern.test(trimmedValue)) return trimmedValue

  const words = trimmedValue.replaceAll('_', ' ')
  return `${words.charAt(0).toUpperCase()}${words.slice(1)}`
}

export function formatTargetUser(value: string): string {
  const controlledLabel = labelDimensionValue('target_user', value)
  return controlledLabel === value ? formatReaderText(value) : controlledLabel
}
