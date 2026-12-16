# Extraction eval · 2026-12-16

Model `claude-haiku-5-5` · 52 hand-labeled events · pages captured from 2026-12-14 · 99 s · 96,233 input + 21,707 output tokens ≈ US$ 0.0205

| Metric | Result | Target | |
|---|---|---|---|
| Date and time correct | 96% | ≥ 90% | PASS |
| Cost classified correctly | 96% | ≥ 85% | PASS |
| Venue and address correct (31 labeled events) | 90% | ≥ 90% | PASS |
| Duplicate pairs left unmerged | 1 | 0 | FAIL |
| Distinct events wrongly merged | 0 | 0 | PASS |
| Events missed | 2 | | |
| Events invented | 1 | | |
| Events returned twice by the model | 1 | | |
| Events production would reject as unsafe (D-21) | 0 | 0 | |

## Errors

| Page | Event | Expected | Got |
|---|---|---|---|
| sf-02 | LOS HIJOS, Tucumán veinte años después (1996 – 2001) | Muestra | start_date=2026-11-28, end_date=2027-03-05, start_time=08:00, cost=free, venue=Fotogalería Municipal, address=1era junta 2451, Santa Fe Ciudad, Santa Fe, 3000 | missed |
| sf-13 | Feria de artesanos y emprendedores Murat | start_date=2026-12-19, end_date=2026-12-20, start_time=16:00, cost=free, venue=None, address=None | start_date=2026-12-19, end_date=2026-12-20, start_time=16:00, cost=free, venue=Murat, address=None |
| sf-14 | El archivo es un hechizo: un taller de desmontaje y creación | Taller | start_date=2026-12-19, end_date=None, start_time=18:30, cost=free, venue=Museo Municipal de Artes Visuales "Sor Josefa Díaz y Clucellas" | MMAV, address=San Martín 2068, Santa Fe Ciudad, Santa Fe, 3000 | missed |

## Invented events

- sf-02: LOS HIJOS, Tucumán veinte años después (1996 – 2001) (2026-11-28 08:00)
