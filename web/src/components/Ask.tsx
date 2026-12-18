/** A question in the chat with two answers: "¿Seguimos?" (D-26), "¿Cómo les fue?" (D-28). */
export function Ask({
  label,
  question,
  no,
  yes,
}: {
  /** What the group is about, for screen readers. */
  label: string
  question: string
  no: { text: string; onClick: () => void }
  yes: { text: string; onClick: () => void }
}) {
  return (
    <div className="resume" role="group" aria-label={label}>
      <p>{question}</p>
      <div className="resume-actions">
        <button type="button" className="secondary" onClick={no.onClick}>
          {no.text}
        </button>
        <button type="button" className="primary" onClick={yes.onClick}>
          {yes.text}
        </button>
      </div>
    </div>
  )
}
