# Extraction eval · 2026-12-14

Model `claude-haiku-5-5` · 31 hand-labeled events · pages captured 2026-12-14 · 48 s · 33,879 input + 10,113 output tokens ≈ US$ 0.0084

| Metric | Result | Target | |
|---|---|---|---|
| Date and time correct | 94% | ≥ 90% | PASS |
| Cost classified correctly | 94% | ≥ 85% | PASS |
| Duplicate pairs left unmerged | 0 | 0 | PASS |
| Distinct events wrongly merged | 0 | 0 | PASS |
| Events missed | 2 | | |
| Events invented | 0 | | |

## Errors

| Page | Event | Expected | Got |
|---|---|---|---|
| pr-09 | La Ciudad Baila – División X | start_date=2026-12-13, end_date=None, start_time=19:00, cost=paid | missed |
| pr-09 | La Ciudad Baila – División X | start_date=2026-12-13, end_date=None, start_time=21:00, cost=paid | missed |
