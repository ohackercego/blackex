import { vi } from 'vitest'

import type { BlackexApiRequest } from '@/global'

/** Install a fake `window.blackexDesktop.api`, the preload bridge every REST helper sends through. */
export function installRestBridge(answer: (request: BlackexApiRequest) => object) {
  const api = vi.fn(async (request: BlackexApiRequest) => answer(request))

  Object.defineProperty(window, 'blackexDesktop', { configurable: true, value: { api }, writable: true })

  return api
}
