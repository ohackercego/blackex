import { describe, expect, it } from 'vitest'

import { isBlackexCloudUrl } from './blackex-cloud'

describe('isBlackexCloudUrl', () => {
  it('recognises production and staging agent hosts, nothing else', () => {
    expect(isBlackexCloudUrl('https://ares-3009.agents.nousresearch.com')).toBe(true)
    expect(isBlackexCloudUrl('https://ares--app.agents.staging-nousresearch.com/')).toBe(true)
    expect(isBlackexCloudUrl('https://agents.nousresearch.com.evil.example')).toBe(false)
    expect(isBlackexCloudUrl('https://my-box.tailnet.ts.net')).toBe(false)
    expect(isBlackexCloudUrl('not a url')).toBe(false)
    expect(isBlackexCloudUrl(undefined)).toBe(false)
  })
})
