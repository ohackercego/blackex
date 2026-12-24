import { describe, expect, it } from 'vitest'

import {
  normalizeBlackexOpenString,
  pathFromBlackexDeepLink,
  pathFromOpenDeepLink,
  resolveBlackexOpenPath
} from './blackex-open-target'

describe('normalizeBlackexOpenString', () => {
  it('accepts hash-router paths and strips a leading hash', () => {
    expect(normalizeBlackexOpenString('/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeBlackexOpenString('#/index-network/intent/1')).toBe('/index-network/intent/1')
  })

  it('maps plugin-scoped blackex:// deep links to the same path', () => {
    expect(normalizeBlackexOpenString('blackex://index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeBlackexOpenString('blackex://index-network/intent/1?focus=true')).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('maps blackex://open/… deep links by stripping the open host', () => {
    expect(normalizeBlackexOpenString('blackex://open/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeBlackexOpenString('blackex://open/settings/plugins')).toBe('/settings/plugins')
  })

  it('rejects reserved blackex kinds and unsafe paths', () => {
    expect(normalizeBlackexOpenString('blackex://blueprint/morning-brief')).toBeNull()
    expect(normalizeBlackexOpenString('blackex://plugin/install')).toBeNull()
    expect(normalizeBlackexOpenString('https://example.com/x')).toBeNull()
    expect(normalizeBlackexOpenString('/../etc/passwd')).toBeNull()
    expect(normalizeBlackexOpenString('index-network')).toBeNull()
  })
})

describe('resolveBlackexOpenPath', () => {
  it('merges structured path + params', () => {
    expect(resolveBlackexOpenPath({ path: '/index-network/intent/1', params: { focus: 'true' } })).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('resolves href the same as a bare string', () => {
    expect(resolveBlackexOpenPath({ href: 'blackex://index-network/intent/1' })).toBe('/index-network/intent/1')
  })
})

describe('pathFromBlackexDeepLink', () => {
  it('builds the navigate path from a plugin-scoped deep-link payload', () => {
    expect(pathFromBlackexDeepLink('index-network', 'intent/1')).toBe('/index-network/intent/1')
  })

  it('builds the navigate path from blackex://open/… payloads', () => {
    expect(pathFromOpenDeepLink('index-network/intent/1')).toBe('/index-network/intent/1')
    expect(pathFromBlackexDeepLink('open', 'agent/42')).toBe('/agent/42')
  })

  it('ignores reserved kinds', () => {
    expect(pathFromBlackexDeepLink('blueprint', 'morning-brief')).toBeNull()
    expect(pathFromBlackexDeepLink('plugin', 'install')).toBeNull()
  })
})
