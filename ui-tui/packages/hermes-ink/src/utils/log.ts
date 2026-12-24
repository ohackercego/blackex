export function logError(error: unknown): void {
  if (!process.env.BLACKEX_INK_DEBUG_ERRORS) {
    return
  }

  console.error(error)
}
