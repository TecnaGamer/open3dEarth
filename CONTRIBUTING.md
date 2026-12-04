# Contributing
Open3DEarth is experimental. Before sending a change, read `AGENTS.md` (rules for evidence labels, no fabricated sources, invariant-first method) and `REQUIREMENTS.md`.
- Small, focused pull requests with tests. CI runs only synthetic-fixture tests; real-region checks are run locally by maintainers.
- Never commit geographic data, generated worlds, credentials or machine-specific paths. New data sources need a licence record in `compiler/terms/registry.json` and a primary-source licence quotation.
- Do not weaken validators or tolerances to make a result pass; fix the cause.
- By contributing you agree your contribution is provided under the repository's software licence.
