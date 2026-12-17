import type { Profile } from '../api/client'
import { profileChips } from '../lib/format'

export function ProfileChips({
  profile,
  onChangeOrigin,
}: {
  profile: Profile
  onChangeOrigin: () => void
}) {
  const chips = profileChips(profile)
  if (!chips.length) return null
  return (
    <ul className="chips">
      {chips.map((chip) => (
        <li key={chip.label}>
          {chip.changeOrigin ? (
            <button type="button" className="chip chip-action" onClick={onChangeOrigin}>
              {chip.label}
            </button>
          ) : (
            <span className="chip">{chip.label}</span>
          )}
        </li>
      ))}
    </ul>
  )
}
