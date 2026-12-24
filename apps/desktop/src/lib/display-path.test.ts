import { describe, expect, it } from 'vitest'

import { displayPath, displayProfilePath, normalizeDisplayPath, pathLeaf } from './display-path'

describe('displayPath', () => {
  it('collapses a macOS home prefix to ~', () => {
    expect(displayPath('/Users/brooklyn/www/blackex')).toBe('~/www/blackex')
    expect(displayPath('/Users/brooklyn')).toBe('~')
  })

  it('collapses a Linux home prefix to ~', () => {
    expect(displayPath('/home/alice/src/app')).toBe('~/src/app')
  })

  it('collapses a Windows user profile to ~', () => {
    expect(displayPath('C:\\Users\\brooklyn\\src')).toBe('~/src')
    expect(displayPath('C:/Users/brooklyn')).toBe('~')
  })

  it('honours an explicit home override', () => {
    expect(displayPath('/opt/work/repo', { home: '/opt/work' })).toBe('~/repo')
    expect(displayPath('/elsewhere/repo', { home: '/opt/work' })).toBe('/elsewhere/repo')
  })

  it('leaves non-home absolute paths alone', () => {
    expect(displayPath('/var/log/system.log')).toBe('/var/log/system.log')
    expect(displayPath('/Users')).toBe('/Users')
  })

  it('normalizes separators and trailing slashes', () => {
    expect(normalizeDisplayPath('C:\\Users\\me\\src\\')).toBe('C:/Users/me/src')
    expect(displayPath('/Users/me/src/')).toBe('~/src')
  })

  it('keeps an already-tildified path', () => {
    expect(displayPath('~/www/app')).toBe('~/www/app')
    expect(displayPath('~')).toBe('~')
  })
})

describe('pathLeaf', () => {
  it('returns the last segment', () => {
    expect(pathLeaf('/Users/me/www/blackex')).toBe('blackex')
    expect(pathLeaf('~/www/blackex')).toBe('blackex')
    expect(pathLeaf('/')).toBe('/')
  })
})

describe('displayProfilePath', () => {
  it('collapses the home the profile folder lives under, wherever that is', () => {
    expect(displayProfilePath('/srv/sandbox/home/.blackex')).toBe('~/.blackex')
    expect(displayProfilePath('/srv/sandbox/home/.blackex/profiles/ops')).toBe('~/.blackex/profiles/ops')
    expect(displayProfilePath('C:\\Users\\me\\.blackex')).toBe('~/.blackex')
  })

  it('keeps every character of a dotted path', () => {
    expect(displayProfilePath('/home/me/.cache/x/.blackex-custom')).toBe('~/.cache/x/.blackex-custom')
  })

  it('leaves a custom BLACKEX_HOME outside a home untouched', () => {
    expect(displayProfilePath('/opt/blackex')).toBe('/opt/blackex')
  })
})
