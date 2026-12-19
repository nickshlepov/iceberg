# ICEBERG — Privacy Agency v0

*What's below the waterline?*

Applied AI research: does a multi-agent design (specialists, an
agency head and a watchdog) assess a website's privacy practices
better than a single well-designed agent?

**Status:** research plan v0.1, work in progress. No results yet.
Built so far: a generator for fictional test sites with planted
issues, an offline capture step, a deterministic strict scorer and
the single-agent baseline (Arm A), run once on ten fictional
development sites. Next: the other arms, a held-out test set, then a
pre-registered sample of Ontario municipal websites. Only fictional
organisations have been assessed so far.

## Approach
- Three arms: single-agent baseline, baseline + blind second check,
  multi-agent Privacy Agency; plus a rule-based reference baseline.
- Data: fictional test sites with planted issues, the OPP-115 corpus,
  and a random sample of Ontario municipal websites, with the
  sampling method fixed before the first sample is drawn.
- Main metric: pooled F1 with strict matching (right type and right
  location), a 0.05 margin, a cost limit and a 20% false-signal limit.
- Scoring by a deterministic script against answer keys fixed in
  advance. Decoys check that the arms do not report non-issues.
- The plan will be pre-registered on OSF and GitHub before any test
  run. The research log is append-only.
- The research-integrity rules are public: see [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

## Repository layout
- `plan/` research plan and governance documents
- `src/` the pipeline: `generator/` (builds a fictional site from a
  spec), `capture/` (serves it offline and records three states:
  before a choice, after Accept, after Reject), `bundle/` (the
  evidence an arm reads), `arms/` (the arms and the finding schema),
  `scoring/` (the scorer)
- `prompts/` versioned prompts and rubric
- `data/` reference data and `synthetic/` fictional test sites
- `tests/` offline tests
- `runs/` run logs and reports (not committed)
- `notebooks/` analysis (empty for now)
- `RESEARCH_LOG.md` dated, append-only research log

## Running the tests
Python 3.11.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
python -m pytest tests/ -q
```

On macOS or Linux, activate with `source .venv/bin/activate`.

The tests are offline and free (146 pass at the time of writing). A
run of an arm calls the Anthropic API and costs money. It needs an
API key in a key file kept outside the project folder. In the terminal
where you run paid commands, set the environment variable
`ICEBERG_ENV_FILE` to that file's full path (a small helper script kept
outside the project can do this). The file holds one line,
`ANTHROPIC_API_KEY=...` (see `.env.example`). Without the variable,
Arm A stops with a message. The steps are run as modules: `src.generator.build`,
`src.capture.capture`, `src.bundle.bundle`, `src.arms.arm_a` and
`src.scoring.score`.

## What is private, and why
Answer keys, held-out test material and per-site specs are kept
outside the repo or git-ignored, so no arm can see them. API keys
are never committed.

## Privacy of results
Results on real websites are published only in aggregate. No
organisation is named, and per-site results are never committed here.

## Licence
MIT, see `LICENSE`.

## Author
Nick Shlepov
