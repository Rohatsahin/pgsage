# Changelog

## 0.1.1

- Fixed: a run measured at 0 ms after the change no longer skips the 0.5 ms absolute-gain floor.
- The skill is now a short core (`SKILL.md`) plus on-demand `references/` (plan analysis,
  proposals, examples); `install-skill` installs both.
- Index and statistics proofs say when the table fits in `shared_buffers` (warm-cache result).
- Index proofs measure the baseline again after the change and keep the faster of the two.
- `evals/prompts.md` with a runner (`scripts/run_evals.py`), and `evals/claims.json` with
  `scripts/check_claims.py --online` to check the skill's PostgreSQL claims against the docs.
- Docs: "best of three" corrected to "best of five".

## 0.1.0

Initial release.

- Command line that prints JSON, an MCP server and an agent skill for tuning PostgreSQL queries.
- Proofs for indexes, extended statistics, settings and query rewrites, measured in rolled-back
  read-only transactions with a noise-aware speedup bar.
- Named connections with secrets kept out of project files, and a `protected` flag.
