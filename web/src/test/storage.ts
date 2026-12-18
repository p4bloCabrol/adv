/** localStorage stand-ins for tests: one that keeps values in memory, one the browser blocks. */

export function memoryStorage(initial: Record<string, string> = {}) {
  const data: Record<string, string> = { ...initial }
  return {
    getItem: (key: string) => data[key] ?? null,
    setItem: (key: string, value: string) => void (data[key] = value),
    removeItem: (key: string) => void delete data[key],
    data,
  }
}

/** Private mode or a site setting: every call throws, as browsers do. */
export const BLOCKED_STORAGE = {
  getItem: (): string | null => {
    throw new DOMException('denied', 'SecurityError')
  },
  setItem: (): void => {
    throw new DOMException('denied', 'SecurityError')
  },
  removeItem: (): void => {
    throw new DOMException('denied', 'SecurityError')
  },
}
