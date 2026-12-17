/**
 * The device ID sent as X-Device-Id (D-24): random, kept in localStorage. Not authentication.
 *
 * crypto.getRandomValues, not crypto.randomUUID: randomUUID exists only on HTTPS pages, and
 * the phone test runs over plain HTTP on the LAN (D-26).
 */
const KEY = 'adv-device-id'
const VALID = /^[A-Za-z0-9-]{8,64}$/

export function deviceId(
  storage: Pick<Storage, 'getItem' | 'setItem'> = localStorage,
  random: (bytes: Uint8Array<ArrayBuffer>) => Uint8Array<ArrayBuffer> = (bytes) =>
    crypto.getRandomValues(bytes),
): string {
  let stored: string | null = null
  try {
    stored = storage.getItem(KEY)
  } catch {
    // Storage blocked (site data off, some webviews): a new ID per visit, the app still works.
  }
  if (stored && VALID.test(stored)) return stored
  const hex = Array.from(random(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0'))
  const id = `web-${hex.join('')}`
  try {
    storage.setItem(KEY, id)
  } catch {
    // Same as above: not saved, still usable.
  }
  return id
}
