# ICEBERG research protocol, version 1.3

How ICEBERG keeps its results honest. Written 18 December 2026 by Nick Shlepov, the researcher. It describes commitments made before any test result exists. Changes are made only by the researcher and are recorded in [RESEARCH_LOG.md](RESEARCH_LOG.md), which is append-only.

## 1. The question and the arms

How well does one AI agent judge a website's privacy practices, does it beat a simple rule script, and do two companies' models agree? Arm A is one Anthropic agent. Arm B is one OpenAI agent with the same instructions and evidence. A rule-based baseline covers the tracking and banner rules only. No hypothesis is tested; results are described with intervals. Until 30 December 2026 the question was whether the two models judge better together (arm C). By a rule fixed in advance, a pretest decided that arm C is not built, so that question is not tested. The metrics and limits are in the research plan in `plan/`.

## 2. The rubric decides

- What counts as an issue is defined by the rubric text, not by the intent of whoever designed a site.
- The rubric is versioned. The first pass under an older version stays on record when a new version is issued.
- A case a reasonable person could argue either way is not a finding. At most it is a neutral borderline: an arm that flags it is neither rewarded nor penalised.

## 3. Answer keys

- Keys are written and validated before any arm runs on a site.
- After an arm's output has been seen, no alias or entry is added to that site's key to match it.
- Development keys are private. Pretest and test keys stay private until the test results are final, and no Claude model sees them before that.

## 4. Corrections

A key may be corrected only in two cases: an unplanned issue that clearly meets the rubric is added, or a planted issue shown to be wrong is removed. Every correction is logged, applied to all arms, and reported with scores before and after. A correction made after an arm's output has been seen is labelled post hoc.

## 5. Rule tables and the baseline

The baseline's rule table is written from a general list, not from the development sites. It is fixed before the first run, its hash is logged with each run, and it is never edited afterwards. Anything the table does not list is never reported as a finding.

## 6. Runs

- A first pass is one run per site. A run is repeated only when a call returned no answer. After three tries without an answer the run counts as failed. One try means one start of the command. A completed run, a refusal, a schema failure or a truncated answer is never repeated.
- There are two exceptions, both on development sites only and both before the pretest: a new rubric version, and a new model version. Every site may then be run once more. The reason is logged first, and the earlier results stay on record and are never mixed with the new ones.
- Runs that the research plan sets in advance are not repeats: the three runs per pretest site and per test site, and the pilot's checks of noise and effort on development sites.
- Paid runs are started by the researcher himself, one step at a time, under a spending cap.
- Model versions are pinned. Once an arm is final, its model does not change, unless a provider withdraws a model; the research plan says what happens then.

## 7. Development, pretest and test sets

- The development set and the test set are authored separately. Shuffling one pool was rejected: the sites are authored, not sampled, and shuffling would blur the different authors of the two sets.
- Some development sites are held out from all tuning, chosen in advance, as an internal check.
- Any tuning is done on development sites only, never on pretest or test sites.
- The pretest was 10 sites, written and checked in the same way as the test sites. It decided one thing only, by a rule fixed before any of them existed: arm C is not built (30 December 2026). No arm, prompt, setting or brief is changed because of it, and no pretest site moves into the test set.
- The making of the pretest and test sites is recorded in private logs. Each is sealed with a fingerprint in the research log when it is closed, and opened after the test results are final.
- The test set is frozen with a recorded hash of its private folder before any arm sees it.
- A municipal sample is the real-world check. A development score is never read as a prediction of a test score.

## 8. Difficulty

Sites are made harder to find issues in, never harder to decide. Difficulty is defined by features and quotas before any pretest or test site is written. The brief was made harder once, after results on the development sites on 21 and 22 December 2026, and has been frozen since 25 December 2026. The mix of levels is in the research plan; `plan/difficulty-spec-v0.1.md` is the early note that defines the features. Results are reported by difficulty level as well as pooled.

## 9. Reporting

Results are reported with their limits: small samples, a Claude model that helps to design and build the arms and builds the scorer, synthetic sites, post-hoc corrections. Intervals are reported, not just point scores. Failed runs count as misses.

## 10. Independent review of documents

A design document may be sent to an independent reviewer, a fresh agent that has not seen the working conversation. Only the researcher decides whether a document is reviewed. The reviewer gets the document and public sources, never keys, secrets, scores or test material. The reviewer is advice only: the research partner records which findings it accepted or rejected and why, and the researcher decides. The reviewer shares a model family with the research partner, so for a high-stakes document a second review by a different model family may be added.

## 11. The log

[RESEARCH_LOG.md](RESEARCH_LOG.md) is append-only. A correction is a new entry, never a rewrite. It contains no keys, no site names and no site-specific designs.

## Change log

- Version 1, 18 December 2026: first version.
- Version 1.1, 26 December 2026: the question and the arms follow research plan v0.2. Section 6 now has the two exceptions. The one for a new rubric version was written down after the rerun of 25 December, which had not followed the old wording; see the log entry of 25 December, 13:00. The one for a new model version was written before the rerun it allows. Section 6 also describes runs planned in advance, and sections 7 and 9 were corrected.
- Version 1.2, 26 December 2026: the pretest and the private logs, following research plan v0.3. Written before any pretest or test site exists. Sections 6 and 8 were corrected to match the plan.
- Version 1.3, 30 December 2026: the question and the arms follow research plan v0.5, after the pretest. The rules for arm C were removed because it is not built.
