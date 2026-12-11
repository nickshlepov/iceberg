# ICEBERG — Privacy Agency v0

*People make mistakes. We find them early.*

Applied AI research: does a multi-agent design (specialists, an
agency head and a watchdog) assess a website's privacy practices
better than a single well-designed agent?

**Status:** research plan v0.1 (draft, not yet frozen). No results yet.

## Approach
- Three arms: single-agent baseline, baseline + blind second check,
  multi-agent Privacy Agency; plus a rule-based reference baseline.
- Data: synthetic test sites with planted issues, the OPP-115 corpus,
  and a pre-registered random sample of Ontario municipal websites.
- Scoring by a deterministic script against answer keys fixed in advance.
- Pre-registered on OSF before any test run.

## Repository layout
`plan/` research plan and governance · `src/` pipeline · `prompts/`
versioned prompts · `data/synthetic/` test sites · `runs/` run logs ·
`notebooks/` analysis · `RESEARCH_LOG.md` dated research log

## Privacy of results
Results on real websites are published only in aggregate. No
organisation is named, and per-site results are never committed here.

## Author
Nick Shlepov