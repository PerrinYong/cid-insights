import { describe, expect, it } from 'vitest'

import { formatReaderText, formatTargetUser } from './reader-text'

describe('reader-facing text', () => {
  it('preserves authored prose', () => {
    expect(formatReaderText('直接执行模型生成命令可能带来破坏性操作风险')).toBe(
      '直接执行模型生成命令可能带来破坏性操作风险',
    )
  })

  it('turns legacy machine identifiers into readable text', () => {
    expect(formatReaderText('agent_permissions_are_too_broad')).toBe(
      'Agent permissions are too broad',
    )
  })

  it('uses controlled target-user labels before the legacy fallback', () => {
    expect(formatTargetUser('small_teams')).toBe('小团队')
    expect(formatTargetUser('security_reviewers')).toBe('Security reviewers')
  })
})
