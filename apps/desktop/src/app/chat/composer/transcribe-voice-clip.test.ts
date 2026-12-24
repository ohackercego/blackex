import { afterEach, expect, it, vi } from 'vitest'

import { blackexApiAs } from '@/api/client'
import { transcribeAudio } from '@/blackex'
import { STT_GATE_TIMEOUT_MS } from '@/lib/stt-gate'
import { transcribeAudioClientDirect } from '@/lib/voice-client-direct'

import { transcribeVoiceClip } from './transcribe-voice-clip'

vi.mock('@/blackex', async importOriginal => ({
  ...(await importOriginal<Record<string, unknown>>()),
  transcribeAudio: vi.fn(async () => ({ transcript: 'from the relay' }))
}))
vi.mock('@/api/client', async importOriginal => ({
  ...(await importOriginal<Record<string, unknown>>()),
  blackexApi: vi.fn(),
  blackexApiAs: vi.fn()
}))
vi.mock('@/lib/voice-client-direct', () => ({ transcribeAudioClientDirect: vi.fn(async () => 'from the provider') }))

const clip = new Blob(['x'], { type: 'audio/webm' })
const tileAgent = { connectionId: 'remote-1', profile: 'quiet' }

afterEach(() => {
  vi.useRealTimers()
  vi.clearAllMocks()
})

// A session tile or a plugin's text field: the same per-agent gate as the composer.
it("a tile's take follows its agent's speech-to-text switch before the client-direct call", async () => {
  vi.mocked(blackexApiAs).mockResolvedValueOnce({ stt: { enabled: false } })
  await expect(transcribeVoiceClip(clip, tileAgent)).rejects.toThrow('Speech-to-text is disabled')
  expect(blackexApiAs).toHaveBeenCalledWith(tileAgent, expect.objectContaining({ path: '/api/config' }))
  expect(transcribeAudioClientDirect).not.toHaveBeenCalled()
  expect(transcribeAudio).not.toHaveBeenCalled()

  vi.mocked(blackexApiAs).mockResolvedValueOnce({ stt: { enabled: true } })
  await expect(transcribeVoiceClip(clip, tileAgent)).resolves.toBe('from the provider')
})

it("a tile's take refuses when its agent's config read fails or stalls", async () => {
  vi.mocked(blackexApiAs).mockRejectedValueOnce(new Error('offline'))
  await expect(transcribeVoiceClip(clip, tileAgent)).rejects.toThrow("Couldn't check")

  vi.useFakeTimers()
  vi.mocked(blackexApiAs).mockReturnValueOnce(new Promise(() => {}))
  const outcome = expect(transcribeVoiceClip(clip, tileAgent)).rejects.toThrow("Couldn't check")
  await vi.advanceTimersByTimeAsync(STT_GATE_TIMEOUT_MS)
  await outcome
  expect(transcribeAudioClientDirect).not.toHaveBeenCalled()
})
