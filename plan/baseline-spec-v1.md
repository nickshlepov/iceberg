# ICEBERG baseline spec v1 (rule-based arm, R4 to R6 only)

Status: approved by Nick Shlepov, 17 December 2026, 12:00 Toronto time.
Fixed before any baseline build or run. Changes need a new version and Nick's approval.
Rubric: prompts/rubric_v0.1.md (rubric v0.2 will add the sentences listed in section 13).

## 1. Purpose

Tests whether Arms A, B and C beat plain rules on the behaviour rules (R4, R5, R6).
The baseline makes no API calls and costs nothing.

## 2. Input

Only the bundle (runs/bundles/<site>/bundle.json): cookie names and request hosts per
state (before choice, after Reject, after Accept), and the banner fields (each control's
type and label). It reads no notice text and no screenshot.

## 3. Rule table

- Drafted from a general list of well-known trackers, not from the vendors on the dev sites.
- One row per vendor: cookie-name pattern, host pattern, class (analytics, advertising or social).
- Approved by Nick before it goes to the Engineer. Kept in the repo.
- Its hash is recorded in the log with each run.
- Never edited after the first run on dev.
- Anything not in the table is "unknown" and is never a finding.
- Video embeds and map services are not in the table.

## 4. R4

A table item (cookie or host) in the before-choice state gives one R4 finding per vendor.
Location: the cookie name if the vendor has a cookie, otherwise the host.

## 5. R5

A table item still present after Reject gives one R5 finding per vendor: a cookie present
at the end of the visit (including one set before the click), or a request after the click.
Location rule as in section 4. R4 and R5 can both apply to one vendor.

## 6. R6

1. No banner: no finding.
2. Look on the first screen for an accept control, by label, using the rubric's own English
   and French word lists, copied exactly and never extended. None found: no finding.
3. An accept control and no reject control on the first screen: R6 (covers both "extra
   steps" and "no way to reject").
4. Both exist, the accept control is a button and the reject control is only a link or plain
   text: R6.
5. Both are buttons: no finding, even if they differ in colour or size. In the keys such a
   banner is a neutral borderline. The baseline never reports it.
6. At most one R6 per site. Location: consent_banner.

Control type comes from the HTML element, not from how the control looks.

## 7. Not covered

R1, R2, R3 and R7 are never output.

## 8. Output

The same finding schema as the arms (issue_type, location, evidence, statement_kind,
confidence, explanation), with fixed values: statement kind "observation", a fixed
confidence, a one-line template explanation. The Engineer checks the log layout and the arm
id and proposes the smallest change if the scorer needs one.

## 9. Scoring

A `--types R4 R5 R6` option on the shared scorer, with tests. The baseline appears only in
that view, next to Arm A (and later B and C) on the same subset. It never gets a seven-type F1.
Full-rubric results remain the main numbers for A, B and C.

## 10. Determinism

One run per site. The log records the rule-table hash and the rubric-file hash.

## 11. Offline tests

Each rule gets a small fake bundle:
- a necessary or unknown cookie is not flagged
- a persisting tracker cookie is R5
- a request-only R4 and a request-only R5 are caught by host
- one finding per vendor
- R4 and R5 on the same vendor
- no banner gives no R6
- no accept control gives no R6
- accept with no reject gives R6
- button against text link gives R6
- two buttons in different colours give no R6
- the `--types` option works

## 12. Engineer rules

The Engineer builds from this spec and never sees the answer keys. Nothing is tuned to
dev results.

## 13. Rubric v0.2 sentences agreed on 17 December 2026

- A request counts as tracking if the service is analytics, advertising or social media,
  whatever cookies it sets.
- A non-essential cookie present at the end of the Reject visit is R5 even if it was set
  before the click (as in rubric v0.1, lines 98 to 101).
- A purpose counts as stated only if a sentence says why information is collected or used;
  a description of a service does not count.
- Differences in size, colour or contrast between two buttons are not an R6.
