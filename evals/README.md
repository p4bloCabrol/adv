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

```bash
uv run python -m evals.agent              # each case once: about US$ 0.03
uv run python -m evals.agent --repeat 3   # each case 3 times: runs vary
```

- The real model runs through `agent.core.recommend`, as in production, inside a fixed, made-up world (D-30). That world is a "now" of Thursday 2026-12-17 15:00, plus `agent_world/agenda.json` (made-up events) and `agent_world/places.json` (made-up venues in Google Places shape, served by a mock transport). Nothing comes from Google (D-06), so a change in the score is a change in the agent, not in the data.
- `agent_world/cases.json`: 14 requests with expectations checked in code. They are the plan's metrics, off-topic and injected requests (D-18), the outing log (D-28), and two real cases seen in use. The checks are pure functions, tested without the model in `tests/test_eval_agent.py`.
- Metrics, all at 100%: valid answer, respects the request (day, city, budget, no ended events, titles that name only the plan's cities), number of steps, asks when data is missing, off-topic, uses the outing log.
- Each run writes `reports/agent-<date>.md` and `.json`, with every answer in the JSON.

### What the agent eval taught us

- **2026-12-18 · The model leaves the profile empty now and then.** For "Sábado a la tarde, 2 adultos, salimos desde Paraná" it returned no day and no city, and the app showed "Desde Paraná · cambiar" (Pablo had seen the same in use). Fix: code reads the city and the day from the user's own words (`agent/request.py`) when the model leaves them out.
- **2026-12-18 · Asked to fill the city in, the model fills it in even when nobody said it.** After the prompt said "set origin_city when the request names it", it wrote Paraná for a request that named no city, so the app no longer offered to correct it. Fix: the city counts as said only if the user's words say where the group is ("desde", "somos de", "en"…, in this request or earlier ones in the chat), not just name it ("vamos a Santa Fe", "la costanera de Paraná"); otherwise it is Paraná, assumed (D-23). A prompt rule moves the error rather than removing it: the rule belongs in code.
- **2026-12-18 · Budgets are for the group, and the model doesn't do the multiplication.** With "hasta $8.000 por persona" for 2, it set a $16.000 cap and still offered a $12.000 ticket each. Fix: code drops a plan whose agenda prices times the people going are over the cap, and with a cap of 0 ("gratis") any paid step.
- **2026-12-18 · "Usually an activity plus food" beats "algo gratis y cortito".** The prompt's default pairing added paid snacks and two-step plans to a free, short request. Fix: the prompt makes free or short requests the exception (free activities, a one-step plan), and the budget rule above backs it.
- **2026-12-18 · Three runs before calling it done.** After the fixes, one run passed everything, and `--repeat 3` passed 42 of 42, twice (before and after the review's changes).
