import { describe, expect, it } from 'vitest'

import { commandLineIsBlackexRuntime } from './blackex-process'

// HX003: process identity comes from a whole argv TOKEN, never an argv substring.
describe('commandLineIsBlackexRuntime (HX003 token matching)', () => {
  it('matches a real Blackex gateway command line', () => {
    expect(commandLineIsBlackexRuntime('blackex\0gateway\0run')).toBe(true)
    expect(commandLineIsBlackexRuntime('blackex gateway run')).toBe(true)
    expect(commandLineIsBlackexRuntime('blackex --profile work gateway run')).toBe(true)
  })

  it('matches a Blackex launched by an interpreter (basename of a path token)', () => {
    expect(commandLineIsBlackexRuntime('/venv/bin/python\0/venv/bin/blackex\0gateway\0run')).toBe(true)
    expect(commandLineIsBlackexRuntime('C:\\Blackex\\blackex.exe gateway run')).toBe(true)
  })

  // The bug this replaces: a bare `.includes('blackex')` matched any of these.
  it('does NOT match an unrelated process whose path merely contains "blackex"', () => {
    expect(commandLineIsBlackexRuntime('vim /home/user/blackex-notes.txt')).toBe(false)
    expect(commandLineIsBlackexRuntime('/opt/blackexbrew/bin/tool --run')).toBe(false)
    expect(commandLineIsBlackexRuntime('node /srv/blackex-dashboard/server.js')).toBe(false)
    expect(commandLineIsBlackexRuntime('cat ~/.blackex/config.yaml')).toBe(false)
  })

  // G2 (#150283): the real unmanaged-gateway launch is `python -m blackex_cli.main … gateway
  // run`, which the executable-basename-only matcher REJECTED — so findRunningGatewayProfiles
  // missed a live gateway at first launch / profile repair. Mirror the canonical Python matcher
  // (gateway.status.looks_like_gateway_command_line): recognize the module entry point, by argv
  // TOKENS not a substring, carrying the gateway subcommand.
  it('matches a module-launched gateway (python -m blackex_cli.main … gateway run)', () => {
    expect(commandLineIsBlackexRuntime('python\0-m\0blackex_cli.main\0-p\0x\0gateway\0run')).toBe(true)
    expect(commandLineIsBlackexRuntime('python -m blackex_cli.main -p x gateway run')).toBe(true)
    expect(commandLineIsBlackexRuntime('/venv/bin/python /venv/lib/blackex_cli/main.py gateway run')).toBe(true)
    expect(commandLineIsBlackexRuntime('python -m blackex_cli.main --profile work gateway run')).toBe(true)
  })

  it('does NOT match a module entry without the gateway subcommand, nor an unrelated blackex-tool path', () => {
    // A blackex_cli.main invocation that is not a gateway (e.g. `chat`) is not a running gateway.
    expect(commandLineIsBlackexRuntime('python -m blackex_cli.main chat')).toBe(false)
    // HX003: no substring; an unrelated tool whose path contains "blackex" is never a runtime.
    expect(commandLineIsBlackexRuntime('/opt/blackex-tool/foo gateway run')).toBe(false)
    // `-p gateway` is a profile value, not a subcommand.
    expect(commandLineIsBlackexRuntime('python -m blackex_cli.main -p gateway chat')).toBe(false)
  })
})
