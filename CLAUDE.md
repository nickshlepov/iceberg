# ICEBERG — notes for Claude Code

## What this project is
Applied AI research by Nick Shlepov. Question: does a multi-agent "Privacy
Agency" assess a website's privacy practices better than a single agent?
v0 covers privacy only. The research plan in `plan/` is the reference for
every method decision; if code and plan disagree, ask, don't guess.

## How we work
- For every change, state in plain words: what changes and why, which files 
  it touches, whether it can change any result, and how it was verified. 
  Nick approves on that basis, not on the diff.
- Nick owns the research. Before changing anything, explain in plain words
  what the change is for and how it fits; then wait for his approval.
- Never edit, create, delete or run anything Nick has not asked for.
  Reading and explaining code is always fine.
- Keep it proportionate: this is a research project, not a legal case.
  Add a safeguard only if, without it, a result would be wrong.
- Small, readable code with comments that say why, not just what.

## Repository layout
- `plan/` — exported snapshots of the plan and related documents.
- `data/synthetic/` — fictional test sites (`sites/`), offline stand-ins
  for third-party scripts (`stubs/`), click paths (`clickpaths/`),
  generator specs (`specs/`), test baselines (`expected/`). Its README lists
  the folder's rules.
- `data/reference/reference.json` — fixed reference list: who runs each
  cookie or domain and what that company says it is for.
- `data/opp115/raw/` — downloaded dataset, never committed.
- `src/capture/` — capture harness: `python -m src.capture.capture dev-01`
- `src/bundle/` — evidence bundle from the latest valid capture:
  `python -m src.bundle.bundle dev-01`
- `tests/` — `python -m pytest tests/ -v`
- `runs/` — outputs; `runs/captures/`, `runs/bundles/` and `runs/municipal/`
  are not committed.
- `RESEARCH_LOG.md` — dated log, append-only.

## Rules that must never be broken
- Nothing in a synthetic site may hint at its planted issues (no comments,
  names or text mentioning issue types, "planted", answer keys).
- Answer keys never go in this repository.
- Held-out test sites never go in `data/synthetic/`.
- Tracking IDs in synthetic sites are always invalid values.
- Any change to `data/synthetic/stubs/` means re-capturing every site.
- Never write API keys anywhere except `.env` (git-ignored).
- `RESEARCH_LOG.md`: add new entries at the end; never edit old ones.
- No real municipality is ever named in committed files.

## Commands
Run everything from the repository root, with the project venv active.
