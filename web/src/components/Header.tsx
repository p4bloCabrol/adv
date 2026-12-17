export function Header({ onNew, canStartOver }: { onNew: () => void; canStartOver: boolean }) {
  return (
    <header className="header">
      <img className="logo" src="/icon.svg" alt="" width="32" height="32" />
      <h1>a dónde vamos?</h1>
      <button
        type="button"
        className="icon-button"
        onClick={onNew}
        disabled={!canStartOver}
        aria-label="Nueva salida"
        title="Nueva salida"
      >
        {/* An SVG, not the "+" character: each font puts that glyph at its own height. */}
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path
            d="M12 5v14M5 12h14"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
        </svg>
      </button>
    </header>
  )
}
