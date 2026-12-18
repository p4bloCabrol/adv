# D-29 · Web interaction tests: Testing Library on jsdom

**Status:** accepted · 2026-12-18

- **Context:** the web's tests render components to HTML (`react-dom/server`, D-26), so they check what a screen shows but not what tapping or typing does. Stage 6 added a screen with choices, keyboard handling and focus, and a review found bugs only interaction shows ("+" on that screen, focus lost). Checked on 2026-12-18: `@testing-library/react` 16.3 supports React 19; it needs `@testing-library/dom` 10; `jsdom` 31 runs on the Node 22 in use.
- **Decision:**
  - Three dev dependencies: `jsdom` (a browser in Node), `@testing-library/react` and its required `@testing-library/dom`. Taps and keys go through `fireEvent`, which comes with them; no `user-event`.
  - Vitest stays on the `node` environment; only interaction tests opt in to jsdom, with `// @vitest-environment jsdom` at the top of the file. Pure logic tests stay fast.
  - Interaction tests query the screen the way a person finds things: by role and name ("Guardar", "Espera: Lo odié"), not by CSS class.
- **Discarded:** `@testing-library/user-event` (closer to a real user, but `fireEvent` covers taps and arrow keys here, and it is one more dependency); `happy-dom` (faster, but less complete than jsdom for focus and ARIA); Playwright or another browser runner (a real browser, but heavy for a few screens; the manual phone test covers the real browser).
- **Revisit if:** the tests need real typing behavior (IME, selection) or a real browser.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-29.
