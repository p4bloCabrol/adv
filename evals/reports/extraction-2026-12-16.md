# Extraction eval · 2026-12-16

Model `claude-haiku-5-5` · 51 hand-labeled events · pages captured from 2026-12-14 · 101 s · 96,233 input + 22,079 output tokens ≈ US$ 0.0207

| Metric | Result | Target | |
|---|---|---|---|
| Date and time correct | 98% | ≥ 90% | PASS |
| Cost classified correctly | 98% | ≥ 85% | PASS |
| Venue and address correct (31 labeled events) | 97% | ≥ 90% | PASS |
| Duplicate pairs left unmerged | 0 | 0 | PASS |
| Distinct events wrongly merged | 8 | 0 | FAIL |
| Events missed | 1 | | |
| Events invented | 1 | | |
| Events returned twice by the model | 1 | | |
| Events production would reject as unsafe (D-21) | 0 | 0 | |

## Errors

| Page | Event | Expected | Got |
|---|---|---|---|
| sf-14 | El archivo es un hechizo: un taller de desmontaje y creación | Taller | start_date=2026-12-19, end_date=None, start_time=18:30, cost=free, venue=Museo Municipal de Artes Visuales "Sor Josefa Díaz y Clucellas" | MMAV, address=San Martín 2068, Santa Fe Ciudad, Santa Fe, 3000 | missed |

## Invented events

- sf-11: El archivo es un hechizo: un taller de desmontaje y creación (2026-12-19 18:30)
