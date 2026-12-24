import assert from 'node:assert/strict'

import { test } from 'vitest'

import { hasWindowsPathPrefix, isExternalVenvHolder, isBlackexOwnedVenvDaemon } from './venv-holder-select'

const SCRIPTS = 'C:\\Blackex\\venv\\Scripts'

test('matches the hindsight daemon shim (exe under venv Scripts + hindsight cmdline)', () => {
  assert.equal(
    isBlackexOwnedVenvDaemon(
      'C:\\Blackex\\venv\\Scripts\\pythonw.exe',
      'C:\\Blackex\\venv\\Scripts\\pythonw.exe -m hindsight_api.main --daemon --idle-timeout 300 --port 9177',
      SCRIPTS
    ),
    true
  )
})

test('Windows path prefix match is ordinal case-insensitive', () => {
  assert.equal(
    isBlackexOwnedVenvDaemon(
      'c:\\blackex\\venv\\scripts\\python.exe',
      'python.exe -m hindsight_api.main --daemon',
      'C:\\Blackex\\venv\\Scripts'
    ),
    true
  )
})

test('excludes external venv holders that are not the hindsight daemon', () => {
  // a user terminal running the blackex CLI from the venv — must NOT be killed
  assert.equal(isBlackexOwnedVenvDaemon('C:\\Blackex\\venv\\Scripts\\blackex.exe', 'blackex chat -q "hi"', SCRIPTS), false)
  // an unrelated python script using the venv interpreter
  assert.equal(
    isBlackexOwnedVenvDaemon('C:\\Blackex\\venv\\Scripts\\python.exe', 'python C:\\tools\\import.py', SCRIPTS),
    false
  )
})

test('excludes exes outside the venv even when the cmdline mentions hindsight', () => {
  assert.equal(
    isBlackexOwnedVenvDaemon('C:\\Other\\pythonw.exe', 'pythonw -m hindsight_api.main --daemon', SCRIPTS),
    false
  )
})

test('prefix boundary: sibling dirs (ScriptsX) do not match', () => {
  assert.equal(hasWindowsPathPrefix('C:\\Blackex\\venv\\ScriptsX\\python.exe', SCRIPTS), false)
  assert.equal(hasWindowsPathPrefix('C:\\Blackex\\venv\\Scripts\\python.exe', SCRIPTS), true)
})

test('null/undefined fields never match', () => {
  assert.equal(isBlackexOwnedVenvDaemon(null, 'x', SCRIPTS), false)
  assert.equal(isBlackexOwnedVenvDaemon('C:\\Blackex\\venv\\Scripts\\pythonw.exe', null, SCRIPTS), false)
  assert.equal(isBlackexOwnedVenvDaemon(undefined, undefined, SCRIPTS), false)
})

// --- isExternalVenvHolder (#62311) ------------------------------------------

test('matches the autostart gateway shim (blackex.exe under venv Scripts)', () => {
  assert.equal(
    isExternalVenvHolder(
      'C:\\Blackex\\venv\\Scripts\\blackex.exe',
      '"C:\\Blackex\\venv\\Scripts\\blackex.exe" gateway run --external-supervisor',
      SCRIPTS
    ),
    true
  )
})

test('matches the dashboard scheduled task (python -m blackex_cli / -m blackex)', () => {
  assert.equal(
    isExternalVenvHolder(
      'C:\\Blackex\\venv\\Scripts\\python.exe',
      '"C:\\Blackex\\venv\\Scripts\\python.exe" -m blackex_cli.main dashboard',
      SCRIPTS
    ),
    true
  )
  assert.equal(
    isExternalVenvHolder('C:\\Blackex\\venv\\Scripts\\pythonw.exe', 'pythonw.exe -m blackex serve', SCRIPTS),
    true
  )
})

test('never matches an unrelated process that merely borrows the venv interpreter', () => {
  // a user's own script running on the venv python — NOT Blackex, must NOT be killed
  assert.equal(
    isExternalVenvHolder('C:\\Blackex\\venv\\Scripts\\python.exe', 'python C:\\tools\\import.py', SCRIPTS),
    false
  )
  // hindsight daemon is selected by isBlackexOwnedVenvDaemon, not here
  assert.equal(
    isExternalVenvHolder('C:\\Blackex\\venv\\Scripts\\pythonw.exe', 'pythonw -m hindsight_api.main --daemon', SCRIPTS),
    false
  )
})

test('never matches a process outside the venv, even with blackex in the cmdline', () => {
  // an editor / shell whose command line mentions the install root (#62445 regression guard)
  assert.equal(
    isExternalVenvHolder('C:\\Windows\\System32\\cmd.exe', 'cmd /c cd C:\\Blackex\\venv\\Scripts && dir', SCRIPTS),
    false
  )
  assert.equal(isExternalVenvHolder('C:\\Other\\blackex.exe', 'blackex gateway run', SCRIPTS), false)
})

test('sibling-dir and boundary safety for the external selector', () => {
  assert.equal(isExternalVenvHolder('C:\\Blackex\\venv\\ScriptsX\\blackex.exe', 'blackex gateway run', SCRIPTS), false)
  assert.equal(isExternalVenvHolder(null, 'blackex gateway run', SCRIPTS), false)
  assert.equal(isExternalVenvHolder('C:\\Blackex\\venv\\Scripts\\blackex.exe', null, SCRIPTS), false)
})
