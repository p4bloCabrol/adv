# D-13 · All code in English; the UI in Spanish

**Status:** accepted · 2026-12-14

- **Context:** the repo is a portfolio piece, read by people who don't speak Spanish. Folder names like `ingesta/` or `datos/` meant nothing to them, and the earlier rule (Spanish for the domain, English for the framework) mixed both languages in every file.
- **Decision:** everything in code is in English: folders, modules, classes, functions, tools, endpoints, database tables, file names and branch names (`stage-N-<name>`). The UI text is in Spanish, because the users are in Paraná and Santa Fe. The plan stays bilingual. Supersedes the "Spanish for the domain" working rule.
- **Discarded:** keeping Spanish folder names with a README per folder as translation (the reader depends on opening each README); renaming only the folders (leaves a mix inside the code).
- **Revisit if:** a Spanish domain term has no faithful English equivalent; then keep the Spanish word in the code and explain it in the glossary.

---
Source: [plan.en.md](../plan.en.md) · Spanish: [plan.es.md](../plan.es.md), section D-13.
