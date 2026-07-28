import { describe, expect, it } from 'vitest'

import { analysisStateLabels } from '@/components/data/analysis-state'

describe('StatusPill', () => {
  it('exposes a textual status instead of relying on color alone', () => {
    expect(analysisStateLabels.review).toBe('待复核')
  })
})
