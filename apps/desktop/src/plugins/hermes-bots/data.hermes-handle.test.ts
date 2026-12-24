/**
 * @blackex belongs to the default bot only while its source has no real
 * (pre-reservation) `blackex` profile. With one, the roster shows exactly one
 * @blackex — the real profile — and the default answers to @default, so a
 * typed @blackex reaches the same profile the backend's message_agent does.
 */

import { describe, expect, it, vi } from 'vitest'

import { botHandle, botMentionTag, claimDefaultHandles, mergeMultiSourceRoster, resolveRosterMentions } from './data'
import { previewKind } from './row-helpers'
import type { RosterRow } from './types'

vi.mock('@blackex/plugin-sdk', async () => {
  const { atom } = await import('nanostores')

  return { atom, host: {}, queryClient: undefined, useQuery: vi.fn(), useValue: vi.fn() }
})

vi.mock('./shared', () => ({ getPluginCtx: () => null, ID: 'blackex-bots' }))

function roster(names: string[]): RosterRow[] {
  const local = { profiles: names.map(name => ({ name })) }

  // What Electron's buildAgentRoster reports for a single local source: bare-name handles.
  const union = {
    agents: names.map(profile => ({
      connectionId: 'local',
      connectionKind: 'local' as const,
      connectionLabel: 'This device',
      handle: profile,
      profile,
      targetProfile: profile
    })),
    primaryConnectionId: 'local'
  }

  return mergeMultiSourceRoster(local, union, 'local').profiles as RosterRow[]
}

describe('the @blackex handle', () => {
  it.each([
    [['default', 'researcher'], 'default'],
    [['default', 'blackex', 'researcher'], 'blackex']
  ])('roster %j shows one @blackex and a typed @blackex reaches %s', (names, owner) => {
    const rows = roster(names)
    const handles = rows.map(row => botHandle(row.name, row))

    expect(handles.filter(handle => handle === 'blackex')).toHaveLength(1)
    expect(rows.map(row => botMentionTag(row)).filter(tag => tag === 'blackex')).toHaveLength(1)
    expect(resolveRosterMentions('@blackex ping', rows, { name: 'researcher' }).map(row => row.name)).toEqual([owner])
  })

  it('names the default @default once a real blackex profile holds the handle', () => {
    const rows = roster(['default', 'blackex', 'researcher'])
    const byName = Object.fromEntries(rows.map(row => [row.name, botHandle(row.name, row)]))

    expect(byName).toEqual({ default: 'default', blackex: 'blackex', researcher: 'researcher' })
    expect(resolveRosterMentions('@default ping', rows, { name: 'researcher' }).map(row => row.name)).toEqual(['default'])
  })

  it('keeps each source separate: a remote blackex profile does not rename the local default', () => {
    const rows = claimDefaultHandles<Partial<RosterRow>>([
      { connectionId: 'local', name: 'default' },
      { connectionId: 'mini', name: 'default' },
      { connectionId: 'mini', name: 'blackex' }
    ])

    expect(rows.map(row => botHandle(String(row.name), row))).toEqual(['blackex', 'default', 'blackex'])
  })

  it("never lets a source's stale 'blackex' handle on its default answer @blackex", () => {
    // An older backend labels its default @blackex even beside a real blackex profile.
    const rows = claimDefaultHandles<RosterRow>([
      { connectionId: 'mini', handle: 'blackex', name: 'default', remoteSource: true },
      { connectionId: 'mini', handle: 'blackex', name: 'blackex', remoteSource: true },
      { connectionId: 'local', name: 'researcher' }
    ])

    expect(resolveRosterMentions('@blackex ping', rows, { name: 'researcher' }).map(row => row.name)).toEqual(['blackex'])
  })

  it('names a DM sender in a row preview by its roster handle', () => {
    const rows = claimDefaultHandles<RosterRow>(
      ['default', 'blackex', 'researcher'].map(name => ({ connectionId: 'local', name }))
    )

    const sender = (name: string, list: RosterRow[]) =>
      previewKind(`Message from 🤖 ${name} (@x): hi`, list, 'local').fromBot

    expect([sender('default', rows), sender('blackex', rows)]).toEqual(['default', 'blackex'])
    // No real blackex profile: the default is still @blackex (#89484).
    expect(sender('default', claimDefaultHandles<RosterRow>([{ connectionId: 'local', name: 'default' }]))).toBe(
      'blackex'
    )
  })
})
