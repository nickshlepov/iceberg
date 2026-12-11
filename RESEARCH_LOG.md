# ICEBERG — Research log

Nick Shlepov. One entry per working session. Each entry answers five questions:
what was I trying to learn, what did I do, what did I see, what did I decide, what is next?
Mistakes and dead ends are recorded too.

---

## 2026-12-10 — Session 1: research plan decisions

**What was I trying to learn?**
Whether the ICEBERG research plan (Privacy Agency v0) is specific
enough to run without deciding anything after seeing data.

**What did I do?**
Reviewed Research Plan v0.1 in a working session (9:45–14:30).
Made and recorded these decisions:
- Main metric: pooled F1, strict matching (type + location);
  duplicates count once.
- Thresholds: +0.05 F1 margin, max 3× baseline cost, 20% false-signal
  limit; "inconclusive" outcome added; 3 runs per site per arm.
- Scoring by a deterministic script; no AI judges findings.
- Confidence: stated by the model on a fixed scale; never affects F1;
  judged by calibration (Brier score).
- Rubric: R2 (closed phrase list) and R6 (three conditions, EN/FR
  word lists) defined narrowly to be decidable.
- Finding schema and matching rules fixed.
- Three captures per site (before choice, after Reject, after Accept);
  one fact can carry several issue types.
- Ontario municipal sample: 80 sites, stratified, pre-registered;
  no-own-site municipalities excluded and counted.
- Models: Claude for baseline/specialists, OpenAI for blind check/
  watchdog; estimated running API budget of about US$100 per month
  from 1 January 2027, up to about 20% overrun acceptable.
- Model change protocol and optional robustness re-run.
- Pre-registration on GitHub and OSF; change control with numbered
  amendments after the freeze.
- Disclosure: aggregate public results; verified findings may go
  privately to the municipality, then the IPC; public naming only
  as a later, separate decision.
- Help2Play wall: never a subject, case study, demo or data source.

Also: drafted the second-labeller role description, wrote answer keys
for dev-01 to dev-03, revised the Constitution to v0.5, and settled
the motto: "People make mistakes. We find them early."

**What did I see?**
Several definitions that looked obvious were ambiguous once tested
("open-ended purpose", "unequal choice", who scores findings,
what confidence means). Narrow definitions are easier to defend.
Neither chat subscription covers API use; the experiment needs
separate pay-as-you-go API accounts.

**What did I decide?**
Everything above. The plan remains a draft (v0.x) until the freeze.

**What is next?**
- Second labeller: daughter checking contacts at Queen's/UBC;
  reminder 17 December; deadline 31 January.
- Set up the public `iceberg` repository in PyCharm (API keys and
  municipal results excluded from Git).
- Check OPP-115 purpose labels; build dev-01 to dev-03 as static HTML.

---

## 2026-12-10 — Addendum: lessons from WageCAN

**What was I trying to learn?**
Whether the method of my CU Boulder project WageCAN meets research
standards, and what ICEBERG should keep or do differently.

**What did I do?**
First-pass review of the WageCAN repository: README, scripts,
validation code and result logs (report PDF not yet reviewed in full).

**What did I see?**
Keep: numbered pipeline blocks with outputs traceable to code; logged
data checks; a simple baseline against complex models; cross-validation
reported with its spread; negative results reported honestly; public
code, data and charts.
Gaps: headline metrics measured on training data (e.g. R² 0.589
in-sample vs 0.280 cross-validated); CV folds not shuffled or grouped
(same occupation in train and test across provinces); no naive baseline
for the wage-stability model; wages not inflation-adjusted; NOC mapping
reviewed only by me; dropped rows not counted.

**What did I decide?**
ICEBERG keeps WageCAN's structure. Its plan already addresses each gap:
held-out test set used once; site as unit with resampled intervals;
baseline in every comparison; independent second labeller;
pre-registration and frozen thresholds.

**What is next?**
- Proposed, to decide next session: add a plain rule-based script as an
  extra baseline for R4–R6 (the ICEBERG equivalent of a naive baseline).
- Possibly revisit WageCAN later to fix the gaps, as a separate task.

---

## 2026-12-11 — Session 2: baseline decision and repository

**What was I trying to learn?**
Whether to add a rule-based reference baseline, and how to set up a
public repository without exposing keys, private material or answer keys.

**What did I do?**
- Confirmed a plain rule-based script as the reference baseline for
  R4–R6 (cookies, trackers, banner buttons); added to Research Plan v0.1.
- Created the public `iceberg` repository (PyCharm → GitHub) and pushed
  the first commit: folder structure, README, `.gitignore`,
  `.env.example`, this log, and snapshots of the Constitution v0.5,
  Research Plan v0.1 and second-labeller role description.
- Kept answer keys outside the repository (private folder), with a
  `.gitignore` rule as a second safeguard.
- Left the Institutional Architecture v0.3 out of the repository: it
  predates the change of direction and conflicts with the plan
  (e.g. five v0 arms instead of three plus the baseline).

**What did I see?**
- `.gitignore` only works for files Git is not yet tracking. PyCharm's
  `.idea` files were staged before the `.gitignore` existed and had to
  be removed with `git rm --cached`.
- Files edited after staging are committed in their staged version
  unless added again; checked `.env.example` with `git diff` first
  (no keys).

**What did I decide?**
- Rule-based baseline: confirmed.
- No contradictory documents in the repository: the Architecture is
  added only after review and update.
- Rule: commit what I write; ignore what the machine generates.

**What is next?**
- OPP-115 check: source, licence, "purpose" label values.
- Build dev-01 as static HTML.
- Later: review and update the Institutional Architecture; choose a
  licence for the repository.

---

## 2026-12-11 — Session 2 (continued): OPP-115 check and dev-01

**What was I trying to learn?**
Whether OPP-115's "purpose" labels can serve R2, and whether a
synthetic site built from its answer key produces exactly the
planted issues.

**What did I do?**
- Downloaded OPP-115: `OPP-115_v1_0.zip` from usableprivacy.org/data,
  2026-12-11, 96,779 KB,
  SHA-256 `305CCB1DDDAAAB5E12F49DECF8B132844EB7FD31FCE284650D77213E5D3E37E2`.
  Stored in `data/opp115/raw/` (git-ignored; checked with `git status`).
- Read the corpus manual and the annotation scheme
  (`categories-july30.xml`).
- Built dev-01 (Town of Brookhaven Falls) as static HTML, with offline
  stand-ins for the Google and Meta scripts, and ran a test capture of
  the three states in a headless browser.

**What did I see?**
- OPP-115 licence: research, teaching and scholarship only, in the
  spirit of CC BY-NC; commercial use needs a separate CMU licence;
  citation mandatory. 115 US policies from 2015.
- "Purpose" is a closed list of 11 values. "Other" = a specific
  unlisted purpose. "Unspecified" = "not explicitly stated or unclear",
  and also the fallback when annotators disagree, so it mixes R1, R2
  and disagreement. Value spelling varies between categories.
- dev-01 test capture matched the key: before choice `PHPSESSID` (F1)
  and `_ga` with Google requests (P2); after Reject no tracking after
  the click; after Accept `connect.facebook.net` (P3).
- Building revealed two accidental R7 issues in my draft notice
  ("with your consent…", "we share… only when the law requires it");
  removed. Also: Chrome's own background traffic appears in captures.

**What did I decide?**
- R2 stays a narrow, closed phrase list; OPP-115 is not R2 ground
  truth. Optional check: compare our R2 hits with OPP-115 labels.
  Narrow rules trade recall for precision; stated as a limitation.
- Capture windows: R4 = load until the click; R5 = requests after the
  click plus non-essential cookies still present at the end.
- Accepted aliases per planted issue; several matches count once.
- R3: covered if the company or service is named, or described so only
  one company fits. Generic wording ("partners", "service providers")
  is not disclosure; reported as a separate R3 count.
- General rule: arguable cases are not findings; logged as borderline.
- Synthetic sites stay minimal; the harness blocks browser noise.

**What is next?**
- Commit dev-01, the updated plan snapshot and this log.
- Build dev-02 and dev-03 in the same way.
- Draft the domain → company list and the generic-phrase list.
- Later: `.gitattributes` for line endings; repository licence;
  review the Institutional Architecture.
