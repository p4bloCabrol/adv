# evals/

Measures how well the system works, with checks written in code. Runs separately from `pytest` because it calls the real model, which costs money.

## Extraction (stages 2 and 3)

```bash
uv run python -m evals.extraction
```

- `pages/`: cleaned text of real agenda pages (what the model actually reads), plus `index.json` with each page's URL, city and capture date.
- `expected_events.json`: the events on those pages, labeled by hand, not from model output. It also lists the pairs of one event seen on two pages.
- Metrics: date and time correct (target ≥ 90%), cost classified correctly (≥ 85%), venue and address (≥ 90%, D-23), duplicates (0), plus missed and invented events, tokens and cost.

Each run writes `reports/extraction-<date>.md` and `.json` (`-run2`, `-run3`… on the same day). Commit the run that closes a change; before discarding the others, write down below what they taught.

### What the eval taught us

Each lesson changed the code, the prompt, the labels or the scoring. Read these before changing any of them.

- **2026-12-14 · Several functions of one show are several events.** The first real pass merged "a las 17, 19 y 21 horas" into one event. Fix: the start time is part of the dedupe key, and the prompt asks for one event per function.
- **2026-12-14 · The model can't be trusted with years.** Paraná writes dates without a year. Fix: code picks the year from the stated weekday (D-14), not the model.
- **2026-12-16 · Label the same event on two pages as a duplicate pair, or the eval blames the model.** Run 1 reported "8 distinct events wrongly merged": they were the same events on a Santa Fe listing and on their own pages, and merging them is right.
- **2026-12-16 · The model drops the part of a title after "|".** It sometimes cut "Río abajo | Muestra" to "Río abajo", so the same event could get two dedupe keys. Fix: the title's description asks for the full title.
- **2026-12-16 · A required field makes the model invent.** With `venue` required, Feria Murat got "Murat" from its title. Fix: `venue` is empty when the page names none, and the eval has a no-venue case.
- **2026-12-16 · An event mentioned on another event's page gets stored twice.** The opening of "Habitar patagonia(s)" mentions a workshop that has its own page. Fix: when a page is one event's own page, an event it only mentions with a link to its own page is read there.
- **2026-12-16 · Loose text matching hides errors.** A substring check passed "25 de Junio 600" for "25 de Junio 60", and "Centro" for "Centro Cultural Juan L. Ortiz". Fix: the street and number must be identical, and venue names are compared word by word (a short name needs at least 3 of the words).
- **2026-12-16 · Runs vary.** The same prompt gave 96% one run and 100% the next. One run is evidence, not proof: when a change is close to a target, run it twice.

## Agent (stage 7)

10–15 requests checked for schema validity, constraints, number of steps, asking when data is missing, use of history and off-topic requests (D-18). Command: `uv run python -m evals.agent`.
