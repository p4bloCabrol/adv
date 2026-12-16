# Extraction eval · 2026-12-16

Model `claude-haiku-5-5` · 52 hand-labeled events · pages captured from 2026-12-14 · 94 s · 98,569 input + 21,142 output tokens ≈ US$ 0.0204

| Metric | Result | Target | |
|---|---|---|---|
| Date and time correct | 100% | ≥ 90% | PASS |
| Cost classified correctly | 100% | ≥ 85% | PASS |
| Venue and address correct (31 labeled events) | 97% | ≥ 90% | PASS |
| Duplicate pairs left unmerged | 0 | 0 | PASS |
| Distinct events wrongly merged | 0 | 0 | PASS |
| Events missed | 0 | | |
| Events invented | 0 | | |
| Events returned twice by the model | 0 | | |
| Events production would reject as unsafe (D-21) | 0 | 0 | |

## Errors

| Page | Event | Expected | Got |
|---|---|---|---|
| pr-08 | Varietales presenta “Quinta Frecuencia” | start_date=2026-12-12, end_date=None, start_time=21:00, cost=paid, venue=Centro Cultural Juan L. Ortiz, address=Racedo 250 | start_date=2026-12-12, end_date=None, start_time=21:00, cost=paid, venue=Centro Cultural Juan L. Ortiz, address=Racedo 250 | Sala Mayor |
