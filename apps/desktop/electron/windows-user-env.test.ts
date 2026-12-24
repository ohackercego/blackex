import assert from 'node:assert/strict'

import { test } from 'vitest'

import { expandWindowsEnvRefs, parseRegQueryValue, readWindowsUserEnvVar } from './windows-user-env'

// ── parseRegQueryValue ─────────────────────────────────────────────────────

test('parseRegQueryValue extracts a REG_SZ value', () => {
  const out = ['', 'HKEY_CURRENT_USER\\Environment', '    BLACKEX_HOME    REG_SZ    F:\\Blackex\\data', ''].join('\r\n')
  assert.equal(parseRegQueryValue(out, 'BLACKEX_HOME'), 'F:\\Blackex\\data')
})

test('parseRegQueryValue matches the name case-insensitively', () => {
  const out = 'HKEY_CURRENT_USER\\Environment\r\n    Blackex_Home    REG_EXPAND_SZ    %USERPROFILE%\\h\r\n'
  assert.equal(parseRegQueryValue(out, 'BLACKEX_HOME'), '%USERPROFILE%\\h')
})

test('parseRegQueryValue preserves spaces inside the value', () => {
  const out = '    BLACKEX_HOME    REG_SZ    C:\\Program Files\\Blackex\r\n'
  assert.equal(parseRegQueryValue(out, 'BLACKEX_HOME'), 'C:\\Program Files\\Blackex')
})

test('parseRegQueryValue returns null when the value line is absent', () => {
  const out = 'HKEY_CURRENT_USER\\Environment\r\n    Path    REG_SZ    C:\\x\r\n'
  assert.equal(parseRegQueryValue(out, 'BLACKEX_HOME'), null)
  assert.equal(parseRegQueryValue('', 'BLACKEX_HOME'), null)
  assert.equal(parseRegQueryValue('garbage', 'BLACKEX_HOME'), null)
})

// ── expandWindowsEnvRefs ───────────────────────────────────────────────────

test('expandWindowsEnvRefs expands %VAR% case-insensitively', () => {
  assert.equal(expandWindowsEnvRefs('%UserProfile%\\h', { USERPROFILE: 'C:\\Users\\jeff' }), 'C:\\Users\\jeff\\h')
})

test('expandWindowsEnvRefs leaves literal paths and unknown refs intact', () => {
  assert.equal(expandWindowsEnvRefs('F:\\Blackex\\data', {}), 'F:\\Blackex\\data')
  assert.equal(expandWindowsEnvRefs('%NOPE%\\x', {}), '%NOPE%\\x')
})

// ── readWindowsUserEnvVar ──────────────────────────────────────────────────

test('readWindowsUserEnvVar returns null off Windows without spawning', () => {
  let spawned = false

  const exec = () => {
    spawned = true

    return ''
  }

  assert.equal(readWindowsUserEnvVar('BLACKEX_HOME', { platform: 'linux', exec }), null)
  assert.equal(spawned, false)
})

test('readWindowsUserEnvVar queries HKCU\\Environment and expands the value', () => {
  const calls: Array<[string, string[]]> = []

  const exec = (cmd, args) => {
    calls.push([cmd, args])

    return 'HKEY_CURRENT_USER\\Environment\r\n    BLACKEX_HOME    REG_EXPAND_SZ    %DRIVE%\\Blackex\r\n'
  }

  const value = readWindowsUserEnvVar('BLACKEX_HOME', {
    platform: 'win32',
    env: { DRIVE: 'F:' },
    exec
  })

  assert.equal(value, 'F:\\Blackex')
  assert.deepEqual(calls, [['reg', ['query', 'HKCU\\Environment', '/v', 'BLACKEX_HOME']]])
})

test('readWindowsUserEnvVar returns null when reg exits non-zero (value missing)', () => {
  const exec = () => {
    throw new Error('reg exited 1')
  }

  assert.equal(readWindowsUserEnvVar('BLACKEX_HOME', { platform: 'win32', exec }), null)
})

test('readWindowsUserEnvVar returns null for an empty value', () => {
  const exec = () => '    BLACKEX_HOME    REG_SZ    \r\n'
  assert.equal(readWindowsUserEnvVar('BLACKEX_HOME', { platform: 'win32', exec }), null)
})
