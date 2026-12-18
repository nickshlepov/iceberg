# ICEBERG research protocol, version 1

How ICEBERG keeps its results honest. Written 18 December 2026 by Nick Shlepov, the researcher. It describes commitments made before any test result exists. Changes are made only by the researcher and are recorded in [RESEARCH_LOG.md](RESEARCH_LOG.md), which is append-only.

## 1. The question and the arms

Does a multi-agent "Privacy Agency" assess a website's privacy practices better than a single agent? Arm A is one agent. Arm B adds a blind second check by a different model. Arm C uses specialists, a head and a blind-first watchdog. A rule-based baseline covers the tracking and banner rules only. The hypotheses and the pass rule are in the research plan in `plan/`.

## 2. The rubric decides

- What counts as an issue is defined by the rubric text, not by the intent of whoever designed a site.
- The rubric is versioned. The first pass under an older version stays on record when a new version is issued.
- A case a reasonable person could argue either way is not a finding. At most it is a neutral borderline: an arm that flags it is neither rewarded nor penalised.

## 3. Answer keys

- Keys are written and validated before any arm runs on a site.
- After an arm's output has been seen, no alias or entry is added to that site's key to match it.
- Development keys are private. Test keys stay private until the freeze and are not seen by any Claude model before it.

## 4. Corrections

A key may be corrected only in two cases: an unplanned issue that clearly meets the rubric is added, or a planted issue shown to be wrong is removed. Every correction is logged, applied to all arms, and reported with scores before and after. A correction made after an arm's output has been seen is labelled post hoc.

## 5. Rule tables and the baseline

The baseline's rule table is written from a general list, not from the development sites. It is fixed before the first run, its hash is logged with each run, and it is never edited afterwards. Anything the table does not list is never reported as a finding.

## 6. Runs

- A first pass is one run per site. A site is re-run only when no answer was billed or given (an error before the call). A completed run, a refusal, a schema failure or a truncated answer is never re-run.
- Paid runs are started by the researcher himself, one step at a time, under a spending cap.
- Model versions are pinned at build and do not change inside the experiment.

## 7. Development and test sets

- The development set and the test set are authored separately. Shuffling one pool was rejected: the sites are authored, not sampled, and shuffling would blur author style and the shared model family between the writer and the arms.
- Some development sites are held out from all tuning, chosen in advance, as an internal check.
- Any tuning is done on development sites only, never on test sites.
- The test set is frozen with a recorded hash of its private folder before any arm sees it.
- A municipal sample is the real-world check. A development score is never read as a prediction of a test score.

## 8. Difficulty

Sites are made harder to find issues in, never harder to decide. Difficulty is defined by features and quotas before any result on the harder sites, and results are reported by difficulty tier as well as pooled. See `plan/difficulty-spec-v0.1.md`.

## 9. Reporting

Results are reported with their limits: small samples, one model family on both sides of the work, synthetic sites, post-hoc corrections. Intervals are reported, not just point scores. Failed runs count as misses.

## 10. Independent review of documents

A design document may be sent to an independent reviewer, a fresh agent that has not seen the working conversation. Only the researcher decides whether a document is reviewed. The reviewer gets the document and public sources, never keys, secrets, scores or test material. The reviewer is advice only: the research partner records which findings it accepted or rejected and why, and the researcher decides. The reviewer shares a model family with the research partner, so for a high-stakes document a second review by a different model family may be added.

## 11. The log

[RESEARCH_LOG.md](RESEARCH_LOG.md) is append-only. A correction is a new entry, never a rewrite. It contains no keys, no site names and no site-specific designs.

## Change log

- Version 1, 18 December 2026: first version.
