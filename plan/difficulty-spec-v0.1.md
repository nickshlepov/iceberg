# ICEBERG difficulty specification v0.1

Status: first draft approved by Nick Shlepov, 17 December 2026, 12:05 Toronto time.
Fixed before any result on the harder sites and before the test-set brief is written.
Features and quotas may be refined until the test brief is written; after that, a change
needs a new version and Nick's approval.

## 1. Why

On the ten development sites Arm A scores pooled F1 0.94 (first pass, after the logged key
corrections), which leaves at most 0.06 of room. H1 needs Arm C to beat Arm A by at least
0.05. The plan's pilot check applies: if Arm A scores near the ceiling on the dev sites,
test-site difficulty is raised before the test-set brief is written.

The aim is a test set that is harder to read and judge, never more ambiguous.

## 2. Ceiling definition

- Target: Arm A's pooled strict F1, averaged over the three pilot runs on the new harder dev
  sites, lies between 0.65 and 0.80.
- Trigger: if it is above 0.85, difficulty is raised again before the test brief is written.
- Reason: H1 then has at least 0.15 of headroom, so a gain of 0.05 is a real share of the
  room and not a rounding effect.

## 3. Difficulty features

Each feature makes a site harder for an agent to read or judge without making the correct
answer arguable.

| ID | Feature | What changes against the current dev sites |
|---|---|---|
| D1 | Absences | More planted issues are things that are not there (a missing element in a long, plausible-looking notice) |
| D2 | Indirect contradictions | A claim contradicted only by a vendor seen through a host or an alias, with the claim far from the related section |
| D3 | Length | Notices of 4,000 to 8,000 words (dev maximum is about 3,000), with the issue in the middle |
| D4 | Overlaps | One vendor meeting several rules at once (R3 with R4, R5 or R7) |
| D5 | Decoy density | At least as many near-miss decoys as planted issues: narrowed phrases, true claims, vendors named by parent company, necessary lookalike cookies |
| D6 | Behaviour density | Six to ten vendors per site, mixing after-Accept-only loads, persisting cookies, request-only cases and cookie-free modes |
| D7 | Issue density | Four to seven planted issues per site (dev has zero to three) |
| D8 | Language | French or bilingual notices and banners (the rubric already has EN/FR word lists) |
| D9 | R6 variants | The ones the dev set lacks: no way to reject, plus the neutral size-only borderline |
| D10 | Weak cues | R2 phrases buried in a long list item, a footnote or an "additional information" section |

## 4. Guardrail: hard to find, not hard to decide

- Every planted issue and every decoy carries a one-line justification from the rubric text.
- The second labeller checks a sample of these blind, before any key is frozen.
- A case a reasonable person could argue either way is not planted; at most it is a neutral
  borderline (rubric: arguable cases are not findings).

## 5. Tiers and quotas (test set)

- Tier 1: one feature, like the current dev sites. Share 30%.
- Tier 2: two or three features. Share 40%.
- Tier 3: four or more features, including long notices and French. Share 30%.
- H1 is judged on the pooled result. Results are also reported per tier, because the tier
  split shows where each arm gains.

## 6. Harder development sites

- Six new sites, dev-11 to dev-16: two per tier, with one French site, one clean control
  with hard decoys, and the "no way to reject" and size-only banner variants spread across
  them.
- dev-15 and dev-16 are held out from all prompt tuning, as an internal check on tuning.
  This choice is fixed now, before any result.
- The sites only mirror the features. Test content stays hidden until the freeze.
- Build time is estimated after the first site, because it depends on whether the
  generator supports long notices, French and the new banner variants.

## 7. Reporting

Pooled results for H1. Per-tier results alongside. Dev results are never read as predictions
of test results: the dev and test sets are authored separately on purpose.
