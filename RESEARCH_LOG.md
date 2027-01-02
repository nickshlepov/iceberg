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

---

## 2026-12-11 — Session 2 (afternoon): dev-02, folder layout, scope

**What was I trying to learn?**
Whether dev-02 can be built cleanly, and what the full synthetic
pipeline (sizes, test material, labeller work) really costs.

**What did I do?**
- Built dev-02 (Quillmoor Public Library) and test-captured it.
- Restructured `data/synthetic/` into `sites/`, `stubs/`, `clickpaths/`,
  `specs/`, with a README of rules.
- Replaced all tracking IDs in the sites with invalid values.
- Defined the evidence bundle; checked OPP-115's categories against R1.
- Reviewed labeller workload, set sizes and how test sites get written.

**What did I see?**
- The first dev-02 draft put the map before any choice: a planted grey
  area (arguable R4). Moved it to load after Accept only.
- Real-traffic leak in the test tool: Chrome opened early connections to
  the real OpenStreetMap, outside the request interception; then, through
  the workspace proxy, past the "no outside address" setting too. Fixed
  with two locks (no proxy, no outside addresses); two clean runs.
- Random tracking IDs could belong to real accounts. Now invalid.
- A shared stand-in change (Meta sets `_fbp`) altered dev-01; re-captured,
  still matches; `_fbp` added as an alias.
- Plan gaps: test-set size never stated; dev set 3 vs pilot of 5.
- Labeller workload was underestimated (~12–15 h, not 8–10).
- OPP-115 categories map directly onto R1's five elements.
- I was adding safeguards faster than value: the project was drifting
  from research into a fortress, and away from code.

**What did I decide?**
- Capture rule: two locks always; any unanswered connection attempt
  invalidates a capture. Tracking IDs in synthetic sites are invalid.
- Evidence bundle: notice, banner first screen, three captures, with
  plain-language company descriptions; identical for arms, baseline
  and labeller; no source code.
- Sizes: dev ~10, test 30; no power simulation.
- Sites come from a generator; dev-01 and dev-02 are its test cases.
- Test material: written by a third-company model (not Claude, not
  OpenAI) from a brief; reviewer flags, builder rewrites, max 3 rounds;
  behaviour checked by machine; 2–3 vendors unseen in dev.
- Labeller: 6 test sites + 8 municipal sites, ~10 h; sentence task
  dropped. Role description updated.
- OPP-115: automatic R1 check on real policies.
- Budget wording: US$100 (about C$140) per month.
- Working rule: add a safeguard only if the result would otherwise be
  wrong, not merely arguable.

**What is next?**
- Code: `src/capture` (harness → evidence bundle), then the generator,
  then arm A on dev-01 and dev-02.
- Then: the brief for the test-set builder (after the generator exists).
- Reference list (domain/cookie → company → stated purpose) and the
  generic-phrase list.

---

## 2026-12-11 — Session 2 (evening): capture harness

**What was I trying to learn?**
Whether the capture harness can reproduce the dev sites' evidence on
my own machine, with no real traffic.

**What did I do?**
Added `src/capture/` (capture, local site server, refusing proxy) and
`requirements.txt` (playwright 1.63.0); installed Playwright's
Chromium; ran `python -m src.capture.capture dev-01 dev-02`.

**What did I see?**
- First run (Claude's workspace, Google Chrome) caught a real evidence
  gap: dev-01's analytics hit to `google-analytics.com` had no
  stand-in. Added one (`empty.txt`); captures then matched both keys.
- Google Chrome made background calls of its own and an early
  connection to OpenStreetMap; browser flags did not stop the latter.
- On my machine (Playwright's Chromium 153): both sites VALID, evidence
  identical to the keys, and no refused attempts at all.
- I was over-engineering traffic protection: with invalid tracking IDs
  the worst case is harmless, and on real municipal sites real traffic
  is exactly what we measure.

**What did I decide?**
- A synthetic capture is invalid only if a page request had no
  stand-in. Other refused attempts are recorded, not decisive.
- Stand-ins exist for reproducibility, not privacy.
- Municipal sites get a separate capture mode with normal traffic.
- Captures stay out of Git for now (`runs/captures/`).

**What is next?**
Evidence bundle (`src/bundle/`), then the generator's first step.

---

## 2026-12-12 — Session 3: Claude Code, regression tests, evidence bundle

**What was I trying to learn?**
Whether an AI coding assistant inside PyCharm can do the typing while
I keep the decisions, and whether the evidence bundle is readable by a
non-technical person.

**What did I do?**
- Installed Claude Code and its PyCharm plugin (subscription login, not
  the API budget); fixed PATH; set manual mode.
- Wrote `CLAUDE.md` so the assistant in PyCharm works from the same
  project rules as the planning chat.
- First edit through it: the capture browser always closes on errors.
- Added automatic regression tests: expected capture facts per dev site
  (facts only, no labels), checked by pytest. Saw them pass and fail.
- Built the evidence bundle (`src/bundle/`): notice with numbered
  sentences, banner first screen with screenshot, three visits with
  plain-language descriptions from a reference list that quotes each
  company's own documentation. Harness 0.2.0. 14 tests passing.
- Read dev-02's readable page myself with the rubric ("frying-pan test").

**What did I see?**
- Reading diffs line by line is not my job; approving intent is.
- The assistant softened Meta's own words ("track visitor activity")
  into a paraphrase. Quoting the company directly is more factual.
- Frying-pan test: I found all three planted issues on dev-02 and left
  both decoys alone, but flagged the site's own choice cookie
  (`qpl_cookie_choice`) as R3/R5 — a false positive. Cause: the rubric
  did not say clearly how a site's own cookies are judged, and "not on
  the reference list" read like a warning.
- A labeller needs basic IT literacy, not "no technical background".

**What did I decide?**
- Roles: Researcher (me) decides and approves; Research Partner (chat)
  method, plan, log; Engineer (Claude Code) writes and runs code with
  my approval; Referee (tests) checks automatically.
- Every change is explained in plain words (what, why, which files,
  can results change, how verified); I approve on that, not on diffs.
- Reference descriptions quote companies verbatim with attribution;
  the verdict-word ban applies to our own wording only.
- Rubric: after Reject only necessary cookies are allowed, whoever sets
  them. R3 is about outside companies; the site's own cookies are judged
  under R4/R5. A choice-storing cookie is necessary. A missing
  description is not evidence by itself.
- Bundle wording for unknown items: "No description available".
- Sentence citations as `notice#S12`; after-click tables say what the
  browser "held", not when a cookie was set.
- Pilot check: if Arm A scores near the ceiling on dev, make test sites
  harder, not the bundle vaguer.
- Role description: basic IT literacy needed.

**What is next?**
- Generator, first step: spec format and a spec that reproduces dev-01.
- Then Arm A on dev-01 and dev-02.

---

## 2026-12-13 — Session 4: first AI findings, generator step 1

**What was I trying to learn?**
Whether a single agent (Arm A) can find the planted issues on dev-01
and dev-02 from the evidence bundle alone, at what cost; and whether
a site can be rebuilt from a short facts-only recipe.

**What did I do?**
- Read Lance Martin's "Unhobbling agent harnesses" (claude.dev blog,
  8 Dec 2026; archived) and turned it into harness rules for all arms:
  goal, reasons and completion criteria instead of ritual steps; no
  boosters; no forced reasoning, cite evidence locations instead; same
  model settings and effort for every arm, recorded; real token limits
  shown; Arm C built as the strongest reasonable agency.
- Updated CLAUDE.md with the approval workflow: plain-words plan,
  one approval per task, accept-edits only inside an approved task,
  paid API calls always approved one by one.
- Created an Anthropic API key (in `.env`, git-ignored; expires 5 Jun
  2027, reminder set for 1 Jun).
- Pinned the model: `claude-sonnet-5-5`, effort high, $2/$10 per
  million input/output tokens (pricing page accessed 13 Dec 2026).
- Built Arm A: rubric v0.1, prompt v0.1, a strict findings schema
  (seven shapes, confidence 0.9/0.7/0.5/0.3), one JSON log per run.
- Ran Arm A on dev-01 and dev-02. Commit `dd9ed40`.
- Built the generator's first step: a facts-only JSON spec, a builder,
  and a check that captures the generated site and compares it.

**What did I see?**
- First call crashed after the API answered: billed (~$0.04), nothing
  saved. Cause: an optional field missing in the newer SDK. Fix: save
  the raw response first, parse second; optional details never crash a
  run. All three calls count toward Arm A's dev tuning.
- Arm A, by eye against the private keys: 5 of 6 planted issues found,
  no false alarms, all four decoys left alone (precision 1.0, recall
  0.83 on two sites). The miss: R1 retention on dev-01, the only issue
  that means noticing something absent from the notice. Everything
  found was visible in the evidence.
- All eight findings came back as "observation" at 0.9: confidence
  says nothing yet on easy sites.
- Cost about $0.035 per site; $0.11 today including the lost call.
  Thinking is hidden (only a signature is returned) but was 582 of
  1,049 output tokens on dev-02, more than half the output cost.
- Small format drift: R6 cited `banner`, not `banner#control:N`.
  Harmless for scoring; a note for the prompt audit.
- The generated dev-01 matches the expected facts and the hand-built
  evidence (same sentence numbers, same requests per state); an
  altered spec makes the check fail. 48 tests pass. Existing captures
  stay valid (fingerprints unchanged).
- Copy-pasting the Engineer's output from the terminal is slow and
  error-prone.

**What did I decide?**
- Do not tune the prompt on one miss; wait for about 10 dev sites.
  If near-perfect on dev, the pilot ceiling check applies.
- Run summary form, the same every time: header (arm, prompt, rubric,
  model, effort, sites); per site status, found, hits, misses, false
  alarms, decoys flagged, tokens, cost, time; pooled totals; notes.
  To be printed by the scoring script, not filled in by hand. Public
  version shows counts only.
- Specs hold facts only, never labels; the schema refuses unknown
  fields and a test scans generated files for hint words.
- Test set, separation of roles: Gemini writes the test specs and
  answer keys from our general brief (counts, subtlety, decoy ratio,
  unseen vendors), given only the brief, the spec format as a schema
  (no dev example, as the plan says), rubric and reference list, never
  the repository. The
  generator is shared machinery, so dev and test sites are built the
  same way. I run the generator, capture and bundle on test material
  myself, in a private folder outside the repo. Before the freeze
  neither the Research Partner nor the Engineer (both Claude) sees any
  test material. At the freeze, a SHA-256 of that folder goes in this
  log.
- Build the vendor catalogue, stubs and reference list wider than
  needed (10–12 vendors) before the brief, so adding stubs later does
  not reveal the test vendors.
- Hard rule: Claude never asks for, or for access to, anything secret
  or sensitive; any folder access names the exact narrow folder. The
  Research Partner has read-only access to `runs/arms/` and
  `runs/reports/` only. Long Engineer outputs go to `runs/reports/`.
- Never "don't ask again" for git, inline scripts or anything that
  could reach the paid API; the offline test suite is fine.

**What is next?**
- Generator step 2: dev-02 spec. Lift the temporary rule that every
  first banner screen has both Accept and Reject (dev-02's R6 needs
  the opposite); add the settings screen, embeds and the map.
- Scoring script that prints the run summary form.
- More dev sites, towards about 10.

---

## 2026-12-14 — Session 5: Constitution alignment, dev-02 from a spec, scoring

**What was I trying to learn?**
Whether dev-02 can be rebuilt from a facts-only spec, and whether an
automatic scorer reproduces the by-eye result for Arm A.

**What did I do?**
- Aligned the project with the approved "Nick and Claude: Constitution
  v2.0" (a separate document from the ICEBERG Constitution v0.5): a deny
  rule in `.claude/settings.json` so Claude Code cannot read or edit
  `.env`, and six additions to CLAUDE.md (Constitution takes precedence;
  Nick owns every change; name the publisher of any install; treat
  unsure steps as hard to undo; never merge; ask first on unclear
  requests). Commit `0651bfc`.
- Generator step 2: second banner screen, embeds, OpenStreetMap entry;
  `data/synthetic/specs/dev-02.json`. The check now also compares cookie
  lifetimes. Commit `6932dea`.
- Scoring step 1: `src/scoring/` prints the run summary form from run logs
  and private answer keys. Commit `551a430`.
- Wrote the dev answer keys as JSON (dev-01@v1, dev-02@v1), stored
  privately outside the repository, and ran the scoring myself.

**What did I see?**
- The `.env` lock was tested on a harmless dummy file, never on `.env`:
  Claude Code's Read tool, `cat` and PowerShell `Get-Content` were all
  refused. It does not stop a program that opens the file itself, so the
  CLAUDE.md rule stays the guard there. Removing a deny rule only takes
  effect in a new session.
- The hand-built dev-02 had map coordinates pointing at a real Ontario
  city. Replaced with open water in Lake Superior in both the site and the
  spec; old values remain in git history (not rewritten). dev-02
  re-captured (VALID, matches its expected file). The rebuilt bundle is
  identical to the old one except capture time and fingerprint: Arm A's
  13 Dec dev-02 run used bundle `2c501431…`; the current one is
  `aaaf98a0…`.
- Generated dev-01 and dev-02 both match their expected files and the
  hand-built evidence; an altered spec is reported as different.
  86 tests pass.
- Scoring reproduces the 13 Dec by-eye result exactly: TP 5, FP 0, FN 1;
  precision 1.00, recall 0.83, F1 0.91; 0 of 4 decoys flagged; cost
  $0.0707. The scorer agrees with the manual check.
- Correction: on 13 Dec I (research partner) said each arm runs once per
  site. The plan has said three runs per site since 10 Dec.

**What did I decide?**
- Pilot: use the three runs per dev site to measure run-to-run spread of
  F1; if it nears the 0.05 margin, raise the runs per test site before
  the freeze. Also run Arm A at medium and high effort as a sanity check
  (higher effort should not score lower). Added to the plan.
- Scoring rules (fixed before the freeze): sentence match = difflib ratio
  of 0.90 or more on normalised text; a decoy counts as flagged only for
  the issue types it tempts; a finding on a borderline case is neutral
  (counted separately); failed runs count their planted issues as misses
  (F1 without them in the notes); R2 clauses are accepted only if listed
  as aliases in the key; domains shortened with a small built-in suffix
  list (revisit before municipal sampling); identical false alarms count
  once, symmetric with hits; type-only score and false-signal rate shown
  alongside; cookie names case-sensitive. A site with no run is reported,
  not counted.
- No new aliases added to the dev keys after seeing Arm A's output.
- Git: when the files are not known in advance, show `git status` and wait
  for my yes; that one yes then covers commit and push.

**What is next?**
- More dev sites towards about 10, starting with dev-03 (designed in the
  private keys, not built yet).
- README.
- Pilot: three runs per dev site, medium vs high effort.

### 2026-12-14 (continued) — dev set design and review rules

- Approved the development set design: 10 sites covering every issue type
  at least 3 times, 2 overlaps, 1 site with no issues, 3 hard sites
  (dev-04, dev-07, dev-10), shuffled so the number gives no hint of
  difficulty. Recorded in the private answer-key document.
- Vendor catalogue fixed at 14 before any test brief: 8 used in dev
  (Google Analytics, Meta, OpenStreetMap, Hotjar, DoubleClick,
  YouTube-nocookie, LinkedIn, Intercom chat) and 6 kept for the test set
  only (TikTok, Microsoft Clarity, Pinterest, X, Vimeo, Amazon Ads).
  Amazon Ads and an AI chat widget were my additions.
- Decided the review of false positives: every test-set false positive is
  reviewed blind to the arm; only two corrections, applied to all arms
  (add an unplanned issue that clearly meets the rubric; remove a planted
  issue shown to be wrong). Arguable findings stay false positives in the
  main result and are counted per arm; only pre-registered borderline
  cases are neutral. Results reported before and after review. Reason:
  the research must not look as though it picks favourable results, and a
  chattier arm (likely Arm C) must not gain from noise.
- Decided two exploratory application addendums, for information only:
  law-firm mode (findings at confidence 0.9 only) and self-protection mode
  (all findings), re-scored from the same runs. Thresholds fixed now.

### 2026-12-14 (continued) — vendor stand-ins built

**What was I trying to learn?**
Whether the generator can reproduce what real vendors' own documentation
says their services do (addresses contacted, cookies set), so the dev and
test sites can use realistic vendors without ever loading a real script.

**What did I do?**
- Built 9 new offline stand-ins: DoubleClick, Intercom, LinkedIn Insight
  Tag, Microsoft Clarity, Hotjar, X website tag, Pinterest Tag (services),
  Vimeo and YouTube privacy-enhanced mode (embeds). With Google Analytics,
  Meta and OpenStreetMap, the catalogue now has 12 vendors. All 8 dev
  vendors are present; 4 of the 6 test-only vendors (Clarity, Vimeo, X,
  Pinterest). TikTok and Amazon Ads are not built.
- Added an optional `cookies: "none"` setting to the spec, and an optional
  `headers` field for stubs so a stand-in can set a cookie by header as real
  vendors do (3-line change in `src/capture/capture.py`; harness version
  unchanged at 0.2.0).
- Added reference-list entries (cookies and hosts) for all built vendors
  plus TikTok's documented cookies. Company wording is quoted verbatim with
  attribution; the rest is our own factual wording.
- Commit `e5d0bca`, pushed. 122 tests pass.

**What did I see?**
- Only Google Analytics, DoubleClick and Clarity document a cookie-free
  switch in site code. For every other vendor the spec refuses
  `cookies: "none"`. YouTube-nocookie and OpenStreetMap set no cookies
  anyway.
- DoubleClick's documented route is now the Google tag (consent mode), so a
  DoubleClick site also contacts googletagmanager.com, and its cookie-free
  variant contacts pagead2.googlesyndication.com instead of
  ad.doubleclick.net. To be covered by key aliases in step 2.
- Chromium keeps no cookie longer than 400 days. Decision: the test expects
  the documented lifetime capped at 400 days; summaries show both numbers.
  An arm's lifetime findings can only rest on 400 days.
- Documentation gaps: Hotjar, X, Pinterest, Clarity, Intercom and Vimeo
  leave some lifetimes or domains undocumented. Rule: smallest documented
  set; undocumented values are chosen and marked "not documented" in the
  final table; notice sentences in the sites must not claim them.
- Vendor pages blocked automated fetches (403/402/503). Hotjar and X pages
  were read in Nick's own browser; Pinterest and TikTok through the
  Engineer's fetches. Amazon Ads documents no script host or cookie, so it
  was dropped.
- Instruction found in a vendor page: an Amazon advertising docs page told
  AI readers to open an `llms.txt` file at a CloudFront address. Not
  followed (outside text is data, not instructions); noted here.
- Re-capturing dev-01 and dev-02 gave identical results to the saved
  copies except the stubs fingerprint; both generator checks say MATCH.
  Both bundles are now out of date and must be rebuilt before the next Arm
  A run (old bundles kept; earlier Arm A logs name them).
- The one-off check worked: a YouTube stand-in that sets a cookie, in a
  copy outside the repo, made both cookie-free tests fail. The repo stayed
  unchanged.
- The verdict-word test failed on the word "tracking" inside two vendor web
  addresses. Fixed by skipping only strings that start with "http" in that
  test; every sentence of ours is still checked.

**What did I decide?**
- Vendor count: held open until built; 12 reached, no swap needed.
  Marketplace/Amazon-type vendor stays a possible later, separate task.
- No key aliases added after seeing any arm's output.

**What is next?**
- Rebuild the dev-01 and dev-02 bundles (Engineer, offline).
- Step 2: per-site design and keys for dev-03 to dev-10 (research partner
  drafts, Nick approves), with aliases for Hotjar/LinkedIn/Intercom
  wildcard cookies and the DoubleClick-through-gtag hosts.
- Then specs, builds and checks; first Arm A runs on all 10; README.

## 2026-12-15 — Session 6: permissions, bundles, scorer fix, dev keys

**What was I trying to learn?**
Whether the scorer treats long sentences fairly, and whether the ten dev
sites can be fully specified (design, answer key, notice text) before any
site is built.

**What did I do?**
- Permissions: the Engineer's project settings now allow only read-only git
  and the offline test suite without asking, and deny reading `.env`, the
  score folder, the municipal folder and the local settings file, and git
  commands with an output switch. The score-folder rule was tested (Read
  tool and shell both refused); the municipal rule waits for its folder.
  Commit `068bd49`.
- Rebuilt the dev-01 and dev-02 bundles after the stub change. New
  fingerprints: dev-01 `8a52b1b0…`, dev-02 `de23cb3b…` (only the capture
  time changed). The old bundles are archived byte for byte; the 13 and 14
  Dec Arm A logs name them. `runs/bundles-archive` is git-ignored
  (`221e7b0`).
- The Engineer wrote the key format down (`key-schema.md`) and validated a
  made-up example with the real loader. I then wrote the answer keys and
  notice texts for dev-03 to dev-10 in the private folders; Nick approved
  each design and validated each key with the real loader. Designs are in
  the private answer-key document. Notice sizes: one short (about 370
  words), four of about 1,000 to 1,300 words, one of about 1,700 and two of
  about 3,000.
- Checked what the scorer does with long sentences (read-only report, then
  one run on made-up text). Fixed it: `autojunk=False` in the sentence
  comparison, five new tests, 127 tests pass. Commit `e983103`, pushed.
- Re-scored the dev-01 and dev-02 Arm A output offline with the fixed
  scorer (written to a new file, old score copy untouched).

**What did I see?**
- Python's text comparison treats very common letters as junk once a text
  reaches 200 characters. An exact quote of a long sentence still scored
  100%, but a near-exact quote (one word missing) of a 230-character
  sentence scored 77.8% (a miss) instead of 98.0%. In the Engineer's test
  with one different word the old score fell as low as 5.6%. Short
  sentences were unaffected.
- The re-score of dev-01 and dev-02 is identical to the 13 Dec result: TP 5,
  FP 0, FN 1, precision 1.00, recall 0.83, F1 0.91, 0 of 4 decoys flagged.
  The single miss is a real miss, not a scorer effect.
- Known scorer limits, now recorded: it cannot tell "do" from "do not"
  (near-opposite sentences score about 91%); a finding goes to the first
  matching entry even if that entry is already hit; any R6 finding counts
  as an R6 hit; the list of two-part domain suffixes is incomplete; cookie
  names are case-sensitive and ID suffixes need `*` in the key. The loader
  now refuses two long near-opposite sentences in one key as an overlap.
- Design lesson: a missing "third-party sharing" element is arguable on any
  site that names its vendors (naming them is needed to avoid an unplanned
  undisclosed-third-party finding). It is therefore not used in the dev set.
- My errors: I first wrote an alias in the wrong form for a decoy (the
  loader caught it at once); I earlier advised "don't ask again" for a
  one-off script, which conflicts with floor rule 5 (no harm; logged in the
  Constitution friction log).
- Instruction found in outside text again: a Claude Code documentation page
  carried instructions addressed to AI agents. Not followed; noted.

**What did I decide?**
- Fix the scorer now, before any scoring that counts, and report both sets
  of numbers. The fix is a method change recorded here, made before any
  test-set scoring.
- Cases that load before the choice and persist after Reject are arguable
  as "rejection not honoured"; they are pre-registered as neutral
  borderline cases on the affected dev sites, before any arm has run on
  them.
- An empty issue list is a valid key (the clean site works).
- Step 3 (specs and builds for dev-03 to dev-10) is not started today.

**What is next?**
- Step 3: one spec per site, facts only, no planted issues and no key. Two
  build questions for the Engineer: whether the generator can build a
  banner with unequal buttons in two variants, and whether a spec can switch
  cookie behaviour per state (after Accept versus after Reject).
- First Arm A runs on all 10 dev sites and scoring (about US$0.35); README.
- Weekend review of the Constitution friction log (19 to 20 Dec).
- Delete the dummy file in the score folder by hand; test the municipal
  deny rule when that folder exists.

## 2026-12-16 — Session 7: generator additions, eight dev sites built and bundled

**What was I trying to learn?**
Whether the site generator can build the eight remaining dev sites exactly
as designed (including two unequal-banner variants and cookie behaviour that
differs between Accept and Reject), and whether every site's captured
behaviour matches its design before any arm sees it.

**What did I do?**
- Asked the Engineer what the generator could already build (read-only
  report). Three of the four needs were small changes or already possible.
- Added three control styles (large coloured button, small grey button,
  faint link) and a per-state cookie setting (cookies after Accept,
  cookie-free after Reject). 16 new tests; the existing dev-01 and dev-02
  sites rebuild byte for byte. Commit `6efaa68`, pushed; 143 tests pass.
  One existing test failed on the first attempt because the new CSS changed
  a pinned file; the fix was to add each CSS rule only when a spec uses it,
  not to change the test.
- Decided that the dev specs (which hold notice text) live in a git-ignored
  private folder inside the repo, never committed.
- Wrote a facts-only build sheet for each of dev-03 to dev-10 (no planted
  issues, no key, no hints). The Engineer wrote each spec, built each site,
  checked that every notice and home-page sentence reached the built site
  word for word, and captured the three states offline. Eight sites, all
  with zero text differences.
- Compared every per-state capture with its private design. All eight
  match; I looked at the banner screenshots of the sites with unequal
  banners and of five equal-banner sites.
- Added a small change so generated sites go through the standard capture
  and bundle path (capture option for generated sites; fingerprints checked
  against the recorded folders; the option is refused together with saving
  expected facts). 146 tests pass. Bundles for dev-03 to dev-10 built in
  `runs/bundles/`; the dev-01 and dev-02 bundle hashes are unchanged. The
  commit hash for this change goes in the next entry.

**What did I see?**
- A build sheet of mine made a vendor that loads before the choice also load
  after Reject. That would have made the site contradict its design and its
  key. The capture showed it; I corrected the sheet, the Engineer rebuilt,
  and the new capture matched. Rule from now on: a vendor that loads before
  the choice does not load after Reject unless a design says so, and every
  capture is read against its design.
- The bundle's sentence splitter treats "Inc." as an abbreviation, so a
  sentence that ends with it merges with the next. One notice sentence (not
  in any key) was reworded before any run. The splitter was not changed.
- The generator allows one sentence per list item. Two-sentence list items
  were written as paragraphs with the same words.
- After a click the capture visits the notice page, so an embed that lives
  only on the home page does not appear in the after-states. This does not
  affect any key.
- Bundled notice sentence counts equal the source counts for all eight
  sites. The sites' own cookies show "No description available" in the
  bundles, as dev-01's does.

**What did I decide?**
- Notice text reaches the bundles and so the API on a paid run. This is
  inherent in the method (the arms must read the notice); the text is
  fictional and written by us. Accepted.
- One design ambiguity (a vendor's timing after Reject) was resolved in the
  direction that keeps the key unchanged and adds no borderline entry.
- No key was changed after seeing any arm's output; no arm has run on
  dev-03 to dev-10.
- Model question: Nick may trial a different Claude model for the research
  chat after the January milestone, keeping the current chat for comparison.
  A handoff package is kept up to date at the end of each session.

**What is next?**
- First Arm A runs on all ten dev sites (about US$0.35 in total; each paid
  run approved one at a time), then scoring by Nick.
- README.
- Friction log goes to Nick's collaboration-rules chat on Friday 18 Dec.

### Addendum, 2026-12-16, 11:05, decided before the first run on dev-03 to dev-10

Rules fixed before any Arm A output on these sites is seen:
- **Runs:** one run per site in this first pass (the three-run pilot comes
  later). dev-03 alone first, as an end-to-end check of a generated bundle;
  then the other nine in one command. dev-01 and dev-02 are run again on
  their current bundles (the 13 Dec runs used older bundles).
- **Re-run rule:** a site may be run again only if no answer was billed or
  given: `api_error`, `bundle_error`, and `harness_error` before the call.
  `ok`, `schema_failure`, `refusal` and `truncated` are never re-run and
  count as they are (a failed run counts its planted issues as misses).
  The scorer uses only the newest log per site, so re-running cannot
  double-count, but only the cases above may be re-run.
- **Who runs it:** Nick, in his own terminal, so every spend is his own
  action and the `.env` deny rule does not come into it.
- **Expected cost:** about US$0.45 to US$0.65 for ten sites; worst case
  about US$6.80, under the Console cap of about US$10.
- No key is changed after seeing any arm's output.


### 2026-12-16, 12:50 — Step 4: first Arm A pass on all ten dev sites

Run by Nick in his own terminal under the rules above: dev-03 alone first (an end-to-end check of a generated bundle), then the other nine. Arm A, `claude-sonnet-5-5`, effort high, one run per site, newest log per site scored. All ten outcomes ok; no re-runs.

- **Cost and time:** US$0.4215 in total (about US$0.03 to US$0.05 per site), 81.4 s. Under the US$0.45 to US$0.65 estimate; far under the US$10 cap.
- **Result (pooled, strict):** TP 21, FP 0, FN 4; precision 1.00, recall 0.84, F1 0.91. The type-only score is the same. False-signal rate 0 of 20 decoys flagged. 2 borderline items flagged (neutral).
- **Per site:** five sites with no miss; four sites with one miss each; the clean site gave an empty answer, which is correct.
- **The four misses**, read from the logs against the private keys (no key changed): two absent notice elements, one visual difference between banner buttons, one indirect contradiction between a neutral vendor name and a claim. They are arm misses, not bundle or key faults. Not checked: whether the arm used the banner image on the banner miss.
- **Planning point:** Arm A at F1 0.91 leaves at most 0.09 for Arm C, while H1 needs +0.05. The dev set is small (25 planted issues), so 0.91 is a first look, not a result. The test set has to be hard enough to leave Arm A room to fail, or H1 cannot be shown either way. To discuss with the second labeller and when planning the test brief.
- The two 13 Dec logs for dev-01 and dev-02 stay on disk; the scorer uses the newest.


### 2026-12-16, 13:55 — README, licence and motto; the 10 January block is complete

- **Commits pushed:** `bbce7c8` (research log: pre-run rules and the step 4 results) and `99bb666` (README and MIT licence).
- **README:** rewritten from the earlier version: status with what is built (no results), approach, repository layout from the real folder names, how to run the offline tests, what is private and why, privacy of results, licence. The pre-registration is described as planned, not done. The Engineer checked it against the repo (no private content, every named folder and module exists, 146 tests pass); the setup lines were written from file names and not run.
- **Licence:** MIT, "Copyright (c) 2026 Nick Shlepov". Before this the repo had no licence.
- **Motto:** the README motto is now "What's below the waterline?". The older motto stays in other documents until Nick aligns them.
- **Open:** `pydantic` is used in three modules but not listed in `requirements.txt` (installed through `anthropic`); to be added as a separate small change.
- **Block status:** steps 1 to 5 of the 10 January plan are done on 16 December (about three sessions were planned). Next: plan Arm B and C, the second labeller, the test-set brief and the pilot.


### 2026-12-16, 18:00 — Correction: one planted issue conflicts with the rubric

- **What I found:** reading the rubric file the arm uses (the R6 section) shows that colour and contrast are out of scope for R6, and the bundle records each banner control's type from its HTML element, not from how it looks. One development site plants an R6 issue whose only feature is that two real buttons differ in colour and size. By the rubric that is not R6.
- **What it means:** the arm's missing finding on that site follows the rubric, so the 13:55 entry's statement that all four misses were arm misses, not key faults, is wrong for that one. The other three misses stand as arm misses. The planted issue was written by the researcher's research partner (a design error), not by the arm.
- **State:** the key is unchanged, no arm was re-run, and nothing was scored differently. The decision is pending: remove the planted issue as a logged correction (the plan's rule for a planted issue shown to be wrong; results reported before and after), leave it as a known error, or change the rubric (not recommended: it would move the goalposts after a result).
- **Consequence for the dev set:** if it is removed, R6 has two planted issues, not three, so one more rubric-compliant banner site is needed.
- **Lesson:** check each planted issue against the rubric text itself, not only against the design intent; the key loader cannot catch this.


### 2026-12-16, 18:15 — Decision: the conflicting planted issue is removed; corrected scores

- **Decision (Nick, option a):** the planted R6 issue that conflicts with the rubric is removed from its development key, and only that entry. Nothing else in that key changed; the site, capture and bundle are unchanged; no arm was re-run. Reason: the rubric excludes colour and contrast from R6. This is the plan's rule for a planted issue shown to be wrong, here shown wrong by the rubric text and not by the arm's output.
- **Arm A, first pass, before the correction:** TP 21, FP 0, FN 4; precision 1.00, recall 0.84, F1 0.91; 0 of 20 decoys flagged.
- **After the correction:** TP 21, FP 0, FN 3; precision 1.00, recall 0.88, F1 0.93; 0 of 20 decoys flagged. Type-only score identical. Only one site changed (one miss became none). Both scoring files are kept; the results are reported both ways, as the plan says for corrections.
- **Consequence:** the development set now has two R6 issues, not three. One more rubric-compliant banner site is needed.
- **Difficulty:** Arm A is near the ceiling on this set (0.93). The plan's pilot check applies: test-site difficulty is raised before the test brief is written. Direction, to be fixed in a written difficulty specification: harder to read and judge (absent elements, indirect contradictions, longer notices, more overlaps and near-miss false signals), never more ambiguous; defined by features and quotas before any result; test results reported by difficulty tier as well as pooled; harder development sites added so tuning Arms B and C can show something.
- **Next:** rule-based baseline decisions, then the difficulty specification, then the Arm B and C designs.


### 2026-12-17, 12:10 — Audit of the other keys, rubric decisions, key promotions, baseline spec, difficulty specification

- **Audit of the other development keys against the rubric text:** no second conflict of the earlier kind (a planted issue the rubric excludes). Three soft spots, decided below.
- **Soft spot 1, cookies that persist after Reject:** the rubric file says a non-essential cookie still present at the end of the Reject visit is R5 even if it was set before the click; the plan says the same. Two development keys had such a case as a neutral borderline entry (a cautious convention from 15 December). A read-only table of cookie names and request hosts per state for all ten bundles (names and hosts only) confirmed both; one other site sets cookies before the choice that are gone after Reject and needs no change; every other item that persists is a planted issue or a necessary-cookie decoy. **Decision (Nick):** promote the two borderline entries to planted R5 issues. Applied by hand in two keys; the entries for one fact take ids with letters (P3a, P3b), because the loader requires unique ids.
- **Scores for that change (Arm A, first pass, no re-run):** before (after the 16 December R6 correction): TP 21, FP 0, FN 3, precision 1.00, recall 0.88, F1 0.93. After: TP 23, FP 0, FN 3, precision 1.00, recall 0.88, F1 0.94; 0 of 20 decoys flagged. The arm had already flagged both items, so the change raises its score. It follows the rubric text, but it was made after seeing the arm's output, so it is a post-hoc correction and is reported both ways. All score files are kept. The development set now has five planted R5 issues.
- **Soft spot 2, "tracking request":** undefined in rubric v0.1. Definition agreed: a request counts as tracking if the service is analytics, advertising or social media, whatever cookies it sets.
- **Soft spot 3, a missing purpose:** the key stays unchanged. The rubric's benefit-of-the-doubt sentence could be read as letting a described service imply a purpose; v0.2 closes that: a purpose counts as stated only if a sentence says why information is collected or used, and a description of a service does not count.
- **Rubric v0.2 (four sentences, to be written as a file):** the tracking-request definition; persisting cookies are R5 even if set before the click (as in v0.1); the stated-purpose sentence; differences in size, colour or contrast between two buttons are not an R6, and such a banner is a neutral borderline in the keys. The v0.1 first pass stays on record; all arms use v0.2 from the pilot.
- **Baseline spec v1 approved** (plan/baseline-spec-v1.md): a rule-based arm for R4 to R6 only, from the bundle alone; its own tracker table, drafted from a general list and hashed in the log; unknown items are never findings; one finding per vendor per issue type; R6 from the control types and the rubric's word lists, colour and size never counted; one run per site; scored only through a new `--types R4 R5 R6` option of the shared scorer, never with a seven-type F1. No API calls, no cost.
- **Difficulty specification v0.1 approved** (plan/difficulty-spec-v0.1.md): features D1 to D10 (absences, indirect contradictions, length, overlaps, decoy density, behaviour density, issue density, French or bilingual, R6 variants, weak cues); the guardrail that hard means hard to find, not hard to decide; tiers 30/40/30 reported per tier as well as pooled; target for Arm A on the harder dev sites between 0.65 and 0.80, with a trigger above 0.85; six new dev sites, two held out from all tuning (fixed in advance).
- **Method note:** the development and test sets stay separately authored, not one shuffled pool: the sites are authored, not sampled; shuffling would worsen author-style leakage and the shared model family (Claude writes and runs the arms); the municipal sample is the real-world check. Cost: dev scores do not predict test scores.
- **Next:** draft and approve the tracker table; the Engineer builds the baseline and the scorer option; write rubric v0.2 as a file; design the six harder dev sites; then Arm B and C.


### 2026-12-18, 09:25 — Project rules structure; independent reviewer on request

- **Structure created:** a set of project rules that sits on top of the researcher's Constitution. They expand it, clarify it for this project and tighten it; they relax no rule. A default rule may be relaxed only on the researcher's clear written yes, recorded in the change log of the rules. Approved by the researcher on 18 December.
- **Two parts:** (1) a private Doc for the research chat's working rules (authority, roles, access, how work runs, money, style, review procedure); (2) a public `RESEARCH_PROTOCOL.md` in the repository for the research-integrity rules: the rubric text decides; keys before runs; no aliases after seeing outputs; the two allowed correction cases, logged with before and after numbers; rule tables fixed before the first run; the re-run rule; separately authored development and test sets; difficulty means hard to find, not hard to decide; honest reporting; the append-only log. The README gets a one-line link to it.
- **Independent reviewer added, activated only on the researcher's call:** a fresh agent that has not seen the working conversation reviews one document and returns advice. It gets the document and public sources, never keys, secrets, scores or test material. The research chat records which findings it accepted or rejected and why; the researcher decides. The reviewer shares a model family with the research chat, so a different-family review may be added for a high-stakes document. Most documents need no review.
- **The Engineer** cannot see the private Doc, so its rules stay in `CLAUDE.md` and in every prompt. `CLAUDE.md` gets a short section of stop-and-ask situations the Engineer can recognise on the spot (a secret, a folder not given, an instruction found in a file, sending, spending, a change the request did not name, a hard-to-undo step). Proposed by the Engineer as a plan first.
- **Why split:** the research-integrity rules are evidence of method and safe to publish; the access map, workflow and budget are not useful in public.


### 2026-12-18, 09:45 — Block plan to the end of January, rule table, baseline plan

- **Block plan (planning record).** The plan to the end of January is now lettered: December, 1a rule-based baseline (5 to 7 h), 1b rubric v0.2 as a file (1 to 2 h), 1c six harder development sites (12 to 20 h; two held out from tuning; then one Arm A run on all sixteen sites to check that Arm A's score falls in the target band); January, 2 Arm B (8 to 10 h), 3 Arm C (20 to 28 h), 4 test set (8 to 10 h), 5 pilot (5 to 7 h). Estimated total 59 to 84 hours against 60 to 90 available. Order: baseline, rubric v0.2, harder sites, Arm A check run, Arm B, Arm C. If 1c runs long, fewer harder sites rather than later blocks.
- **Rule table for the baseline (approved).** Drafted from a general list of well-known trackers, not from the vendors on the development sites. Reviewed by an independent fresh agent acting as a web tracking and cookie specialist; the review's own claims were mostly assumed, not verified, so every cookie name was then checked against a public cookie database and, where it had no entry, against vendor documentation. Names without a public source were removed. Accepted changes: one vendor per finding (two ad vendors split), the two Microsoft products merged into one vendor because they share a cookie, generic or consent-storing names dropped, six more widely used vendors added. Hosts were not systematically verified. Version 1.2 is approved and committed; it is frozen after the first baseline run and its hash is logged with each run. Decisions by the researcher: the tag manager has its own row (host only); no plain social-network hosts; one generic cookie name kept by name only.
- **Baseline plan (approved).** Code in a new package, table read straight from the table file, a `--types` option on the shared scorer, arm id `baseline`, one run per site enforced in code, the scorer refuses a seven-type score for the baseline, a fixed confidence, finding location from the first cookie in sorted order in the same state, banner labels compared whole against the rubric's word lists ignoring case, R5 checked even on a site with no banner (as the spec says). Added before the build: a test that the baseline's word lists equal the lists parsed from the rubric file, because the plan had quoted them from memory. Tests use vendors that are not on the development sites. No run on the development sites yet.
- **Method note.** The independent review caught issues the author missed (shared cookie, generic names, overlapping hosts) and also made unverified claims; keeping the accepted and rejected findings with reasons is part of the record. The review is advice; the researcher decides.


### 2026-12-18, 10:10 — First baseline run on the development sites; R4 to R6 view with Arm A

- **Run.** The rule-based baseline (spec v1, rule table v1.2, code committed before the run) ran once on each of the ten development sites at 10:02 Toronto time. All ten outcomes `ok`; no API call; cost US$0; about 0.1 s in total. Hashes recorded in each log: rule table `75830f7b…4624`, baseline spec `38642038…f808`, rubric v0.1 `9a36f0a6…aa28` (full values are in the run logs). The table is now frozen: no edit after this run.
- **Scores, R4 to R6 view only (planted issues of the other four types left out), same ten sites, strict scoring, one run per site, first pass.** Baseline: TP 12, FP 0, FN 0, precision 1.00, recall 1.00, F1 1.00; decoys flagged 0 of 12. Arm A (same view, first pass, run of 16 December, cost US$0.4215 for the full ten-site run): TP 12, FP 0, FN 0, F1 1.00; decoys flagged 0 of 12. The baseline never gets a seven-type score.
- **Reading.** On these ten sites the plain rules tie Arm A on the behaviour rules, and both are at the ceiling. The development set therefore cannot show an advantage on R4 to R6 for any arm, only a tie. This is a limit of the development set, not a result about the arms: the sites use well-known vendors that are in the general rule table, one or two behaviour issues per site, and clear cues. The table was written from a general list and frozen before any development result; nothing was tuned to the sites.
- **Consequence for the harder development sites.** The difficulty specification already asks for more behaviour density, weaker cues and issue overlaps. One further point is added after seeing this result and is recorded as such: some harder sites should include analytics, advertising or social services that are not in the frozen table (a plain rubric v0.2 case), so that the comparison with rules is informative. The table is not changed.
- **Next.** Rubric v0.2 as a file; first harder development site.


### 2026-12-18, 11:45 — First harder development site built

- **Site.** The first of six harder development sites (tier 2: decoy density, behaviour density and issue density, with one weak cue) was written, built and captured. About 50 minutes from the researcher's request to a built and captured site, including a fresh-reader review, the answer key and the infrastructure below. The key is written and kept in the private folder; it was written before any arm or baseline saw the site.
- **Notice reviewed blind.** A fresh agent read only the notice text and listed what looked like problems. It found the open-ended purpose sentence with high confidence and found none of the behaviour-only problems, as intended. Its findings on how the text gave itself away were mostly accepted (the sentence moved out of a catch-all section, a repeated decoy sentence merged, one retention line added); its remarks about ordinary recipient categories were rejected. The researcher approved the revised notice.
- **Invented tracker, by design.** One vendor on the site is invented and is not in the frozen rule table. It has a new offline stand-in. Because it has no real company text, it has no entry in the reference list, so the bundle gives its host no description; a decision of the researcher. The one existing test that requires a reference entry for every catalogue host now skips invented vendors by name, and a new test requires that invented vendors never get an entry.
- **Generator.** A cookie banner may now have no notice link. Older specs build byte for byte as before (existing test).
- **Captures out of date.** Adding a stand-in file changed the stubs fingerprint, so every earlier capture is out of date. The earlier baseline and Arm A logs keep their bundle hashes; the facts will be compared before and after a re-capture. Decision of the researcher: no re-capture until the six harder sites are built, so that it happens once.
- **Prediction recorded before scoring.** The rule-based baseline should find the one vendor in its table (two of the four tracking-behaviour entries) and miss the invented vendor.
- **Tests.** 227 offline tests pass (212 before). The text check reported no differences between the notice and the page, and on a deliberately altered copy it reported both changed sentences.


### 2026-12-18, 12:15 — Second harder development site; naming rule for private files

- **Site.** The second of six harder development sites (tier 1: one difficulty feature, an indirect contradiction between a notice claim and what the site does) was written, built and captured with existing vendors only. No generator, test or stand-in change was needed; the tests still pass (227). The researcher decided not to use a fresh-reader review for this site, because it is not among the hardest and its one planted cue is a clear phrase. The answer key was written before any arm or baseline saw the site.
- **Design change before the build, recorded.** One planned decoy (a chat widget whose cookies stay after Reject) was replaced by necessary first-party cookies and a consented tracker. Reason: under the rubric's R5 sentence a non-essential cookie left after Reject counts, so the chat decoy would have been arguable. A decoy has to be decidable. The change was made before any run.
- **Build check.** The capture matches the design in all three states; the text check reported no differences (72 sentences, 10 headings).
- **Prediction recorded before scoring.** The rule-based baseline finds nothing on this site (no tracker runs before the choice and no cookie remains after Reject).
- **Captures.** Only the first and second harder sites have current captures; every earlier capture is out of date since the stub change of 11:45. Still deferred until the last harder site, then one re-capture with a before and after comparison of the facts.
- **Naming rule (decision of the researcher).** An answer key and a build spec had the same file name in two folders. Private build specs are now `dev-NN-spec.json` in `private/dev-specs/`; answer keys keep `dev-NN.json` in the private keys folder, because the scorer requires a key's file name to equal its site id. The Engineer found no tracked file naming the old spec paths; four lines in two untracked helper scripts were updated.
- **Time.** About 20 minutes of the researcher's time from approval to a built and captured site, no new infrastructure.


### 2026-12-18, 15:45 — Tier mix revised; third harder development site built

- **Tier mix changed (decision of the researcher).** The first draft of the third harder site had one easy feature and was rejected as too easy: two of the six harder sites had been spent on easy designs, which defeats the purpose of the set. From the third site on, all remaining harder sites are tier 2 or tier 3; the second site stays as the one easy site. This replaces the 30/40/30 tier split in the difficulty specification v0.1 for the remaining four sites. One clean control with hard decoys is still planned among the later sites.
- **Site.** The third harder site (tier 3) has a long notice (about 3,900 words, 21 sections), one missing disclosure element, one weak-cue open-ended purpose, two contradicted claims, a banner whose reject option is only on a second screen, six services and one invented tracker that behaves the same in every consent state. Eight planted entries and eleven decoys. The answer key was written before any arm or baseline saw the site.
- **Notice reviewed blind (required by the researcher).** A fresh agent read only the notice text. It found the missing element, the open-ended purpose and the contradicted claim with high confidence, and none of the behaviour-only problems, as intended. Accepted: seven wording changes that reduced how much planted sentences stood out, and six genuine inconsistencies it found between sections, all fixed. Rejected: remarks about recipients named by role, which is normal in a notice. The researcher approved the revised notice.
- **Build check.** The capture matches the design in all three states, including reject through two clicks; the text check reported no differences (214 sentences, 21 headings). No change under `src/`, `tests/` or the stubs folder, so the captures of the first and second harder sites stay current.
- **Prediction recorded before scoring.** The rule-based baseline finds the banner issue only, and misses the invented tracker on both behaviour rules.
- **Test finding, not caused by this work.** One offline test (the one-run-per-site check) failed once: two runs in the same clock tick got the same log file name and the second write was refused. It passed 227 of 227 after the second site and nothing under `src/` or `tests/` changed, so it is a timing-dependent test. Not re-run until the fix is decided; the researcher decides.


### 2026-12-18, 16:50 — Fourth harder development site; second invented tracker; flaky test fixed

- **Site.** The fourth harder development site (tier 3) is a bilingual notice: an English version and a French version on one page, about 5,060 words in all. It has one missing disclosure element (a rights statement), one open-ended purpose in a closed-phrase form, two contradicted claims, one invented tracker that sets a cookie before any choice and keeps it after the reject choice, one named-nowhere social tracker that loads after the accept choice, six services, and ten decoys against eight planted entries. The planted sentences exist in both languages and the key accepts either. The answer key was written before any arm or baseline saw the site.
- **Notice reviewed blind.** A fresh agent read the whole notice in both languages and found the missing element and the open-ended purpose with high confidence, and none of the behaviour-only problems, as intended. Accepted: one decoy moved because it contradicted the planted sentence, a consent condition added to one named vendor so a claim about the invented tracker was decidable, a date claim without a date removed, several French errors fixed, and the structural giveaways reduced. Rejected: remarks about recipients named by role, and the remark that the open-ended purpose reads as planted, which no wording avoids.
- **Second invented vendor (decision of the researcher).** Every vendor in the general rule table already ran after the accept choice, so the rule-based baseline would again score full marks on them. A second invented vendor, with an offline stand-in and no reference-list entry, gives the baseline something it cannot know. Unlike the first, it also sets a first-party cookie. Tests were written first and seen failing; the offline suite is now 240 tests.
- **Captures.** Adding the stand-in changed the stubs fingerprint again; every earlier capture is out of date. Still deferred: one re-capture of all sites after the last harder site, with a before and after comparison of the facts.
- **Build check.** The capture matches the design in all three states; the text check reported no differences (284 sentences, 34 headings). Known limits of the generator, left as they are: every page is marked English and the navigation labels are English only.
- **Prediction recorded before scoring.** The rule-based baseline finds nothing on this site.
- **Flaky test fixed.** The one-run-per-site test failed once because two runs in one clock tick got the same log file name. Log names now end in a short random part; a new test fixes the clock to prove it. Logs already on disk keep their names.
- **Commits.** The log-name fix (`a74203e`) and the second invented vendor with its tests (`1152e79`) were each committed on their own before this entry. The site files, answer key and design entry stay private and are not in the repository.


### 2026-12-19, 10:30 — Clean control built; failed-run rule fixed before any run; plan change for the last harder site

- **Clean control built.** The fifth harder development site (tier 3, about 4,950 words, 18 sections) has no planted problems on purpose. Its answer key has an empty issues list and 23 decoys: the five tracking tools after the accept choice, necessary and choice cookies, a map and a video player that load before any choice, a third party named only by company, six open-ended-looking phrases that are not statements of data use (three placed inside data-use sections), a retention list, a rights section without a rights heading, a banner with an unneeded second screen, and four true claims. It is held out from tuning. Purpose: the false-signal limit (any arm above 20% is unacceptable) needs a site where every finding is wrong. The answer key was written before any arm or baseline saw the site.
- **Notice reviewed blind.** A fresh agent found no clear-cut defect and a handful of real slips, all fixed (a contradiction about who sends alert emails, a wrong cross-reference, a sharing statement wider than the stated purposes, missing retention items, an app named but not covered, small mismatches). Its best point was about the decoys: a section announced its own keyword traps. They were moved into the data-use sections. The revised version was not read again.
- **Build check.** The capture matches the sheet in every state; the text check reported no differences (298 sentences, 18 headings); the offline suite passed (240 tests). One build-sheet error of mine was found by the pre-build check (list items with more than one sentence) and fixed in the notice.
- **Scoring check on a key with no planted issues (read from the code, not run).** Such a key loads and scores; nothing divides by zero; scored alone, recall and F1 print as not applicable; pooled with other sites the clean site can only lower precision. Only decoys feed the false-signal rate, so a false alarm that matches no decoy counts against precision only. A test for this case is queued as its own task.
- **Rule fixed before any run (decision of the researcher).** A failed run was adding its decoys to the false-signal denominator with none flagged, which made failure look good. A failure that is not the arm's own (error before the call) is re-run, as the protocol already says. An arm's own failure (schema failure, refusal, truncated answer) counts its planted issues as misses and is left out of the false-signal rate, and the number of failed runs is printed beside the rate. An arm with failed runs on 20% or more of the sites (3 or more of 15) is reported as unreliable. For the multi-agent arm, provisionally (to be confirmed before it is built): a site is failed if no final answer was produced, degraded if a specialist step failed but a final answer was produced; degraded runs are scored, counted separately, and count with failed runs toward the 20% line.
- **Plan change (decision of the researcher).** The last harder site is held until one run of the single-agent arm on all sites shows whether the harder sites reach the target band. Order: finish this site, move the key file outside the project folder, fix the scorer for failed runs, then one re-capture of all sites, bundles, a free baseline run on the new sites, and one paid run (about US$0.25, approved separately). If the band is reached, the last site may be skipped or made smaller.
- **Session start.** A project setting now starts new Engineer sessions in asking mode (checked once on a fresh start). The change to the committed settings file is part of the next commit.


### 2026-12-19, 12:00 — API key moved outside the project; scorer fixed for failed runs; clean-control tests

- **API key kept outside the project folder (decision of the researcher).** The single-agent arm now reads its key only from a key file outside the project folder, named by an environment variable. It has no fallback to any file in the project folder. It stops with a plain message, naming only the variable and never a path or a value, when the variable is not set, the path is relative, the path points inside the project folder (compared without regard to upper and lower case, because Windows treats them alike), the file is missing or unreadable, or the key line is missing or empty. It reads the file directly and does not copy the key into the process environment, so a key already set in the environment is never used and the key in use is always the one in the file. Nine new tests, written first and seen failing, use made-up files only and call only the new function, so the real key was never touched; the offline suite went from 240 to 249 and passed. The code diff was read before the commit (`4ec4f14`).
- **Where the variable lives.** Not as a permanent setting of the computer. It is set only in a separate terminal window, outside the code editor, used for paid commands, so the coding assistant never inherits it. A small helper kept outside the project sets it for one window. This holds the same on every machine and for every project, with one variable name and one key per project and machine.
- **What this does and does not protect.** The main protection is placement: the file is outside the project, outside the folders the coding assistant is given, and never opened in the editor. Reports found during this work say that deny rules for absolute Windows paths are not always enforced, so a private deny rule for the key folder is a second layer, not a guarantee. A shell command can still read a file that the file tools may not. Checked for free, with no API call, in the separate window: with the variable set the program reports that the key file is found and prints no value; without it, it stops with the message above.
- **Carry-over.** When the second arm's provider is built in January, its key goes in the same outside file and is read through the same checked function; no second way of finding a key is added.
- **Scorer: failed runs (decided at 10:30, now built).** A failed run is now left out of the false-signal rate, in both the decoys flagged and the decoys total, and the number of failed runs is printed beside the rate (also `failed runs: 0`). Precision, recall and F1 are unchanged: a failed run's planted issues are still misses. The count and the existing "F1 without failed sites" note read from one list, so they cannot disagree. A site counts as failed when its run log's outcome is anything other than `ok`, or is `ok` with findings that are not a list. Committed as `e10b3f9`.
- **Scorer: clean-control and subset-view tests.** Thirteen new tests use a made-up key with no planted issues and one decoy of each type. A wrong finding on a decoy is a false alarm that flags exactly that decoy; one false alarm of each type alone gives precision 0.00 with recall and F1 not applicable; a run with no findings at all is a perfect run (no false alarm, rate 0 of 6, everything not applicable); a failed copy of the clean site is left out of the rate; and the same failed-run rule holds in the subset view used for the baseline (R4 to R6 only). Eleven of the thirteen check behaviour that already existed and could not be seen failing. The two failed-run tests were shown failing by putting the old line back for one run and restoring it; the diff of the scoring code then matched the committed change line for line. The offline suite is now 265 tests, all passing. No result of any earlier run changes.
- **Commits today.** `60441e3` (log entry and the start-in-asking-mode setting, as announced at 10:30), `4ec4f14` (key file), `e10b3f9` (scorer). No site files, answer keys or private paths are in the repository.
- **Next.** One re-capture of every out-of-date site, with a before and after comparison of the facts; then bundles, a free baseline run on the new sites, and one paid run of the single-agent arm (about US$0.25, approved separately) to see whether the harder sites reach the target band.


### 2026-12-19, 12:35 — All sites re-captured with no change in what they show; bundles for the five newest sites; prediction for the clean control

- **Re-capture (decision of the researcher, made on 18 December).** All 15 development sites were captured again, once each, with the project's own capture command, and every capture was valid on the first try. A before-and-after comparison of the facts found 0 unexplained differences on all 15 sites: banner controls, text and screenshot fingerprint, cookies with domains, paths and lifetimes, third-party hosts, which stand-in answered each host, blocked hosts, the notice, validity, and the harness and browser versions are identical. The only differences are the expected ones: capture time, the stubs fingerprint (sites 1 to 13, because two stand-ins were added after they were captured; both commits only add lines and remove none, checked in the commit history), and, for the five newest sites, the site and clickpath fingerprints.
- **Why the fingerprints of the five newest sites differ.** Those captures were made with a helper script that passes the site folders as relative paths; the project's check writes the same paths in absolute form, which gives another value for the same files. A read-only script recomputed both forms from today's files: the relative form equals the stored value on all five sites, so no file changed after capture. The comparison accepts these differences only when that recomputation holds. Consequence, carried over: the helper script writes captures that the bundle builder would refuse as out of date even when nothing changed; it needs fixing (absolute paths, or a path-independent fingerprint) before the next site is captured.
- **Earlier runs are unaffected.** Bundles exist for sites 1 to 10, and each was built from exactly the capture chosen as "before"; the earlier baseline and single-agent runs therefore saw content identical to today's captures. By decision, those ten bundles are not rebuilt, so every later arm sees the same input bytes (40 files, hashes recorded before and verified after the new builds). The old captures were copied aside with matching SHA-256 values and not changed.
- **Bundles for the five newest sites** were built from the new captures, free of cost; each records the capture it was built from. Offline suite: 265 tests, all passing; nothing under the code, tests, data or the generated sites changed.
- **Prediction recorded before the baseline runs on the five newest sites.** For the clean control, from reading the frozen rule table, the baseline specification and the new capture, without running anything: the baseline should report nothing at all for R4, R5 or R6. Before a choice, the only items are two necessary cookies and the map and video hosts, which the table leaves out on purpose; after Reject, only necessary and choice cookies remain and nothing is requested after the click; and the banner's first screen has an Accept button and a Reject button of the same kind. After Accept, six vendors would match the table, but no baseline rule looks at that state. If this holds, the baseline scores no false alarm on the clean control; it cannot show anything about the decoys that need reading, only that its rules stay quiet where nothing is wrong.
- **Scope of the next paid run, corrected.** The single-agent arm already ran once on sites 1 to 10, and the protocol allows a re-run only when no answer was billed or given, so the next paid run covers the five newest sites only. At the earlier rate of about US$0.04 a site the cost would be about US$0.2; the new notices are 4,000 to 5,000 words, so US$0.2 to US$0.4 is the working range. It needs its own approval before it runs.
- **Next.** The free baseline run on the five newest sites (one run per site), then one paid run of the single-agent arm on the same five sites, to see whether the harder sites reach the target band.


### 2026-12-19, 12:45 — Baseline on the five newest sites matches every prediction; answer-key format fix

- **Answer-key format fix, before any scoring.** The scorer refused the key of the fourth harder site when it loaded: two R7 issues listed their French sentence aliases as plain text instead of sentence entries, and one R7 decoy used the two-list form that only issues accept (a decoy needs a plain list of complete entries). The Engineer, read-only and without opening any key, quoted the key format and the matcher from the code; the key was corrected from that. Only the alias blocks of those three entries changed; the main locations, targets, other entries and counts are identical (compared field by field). The decoy's aliases now hold every sentence and target pairing the old form allowed. No alias was added or widened after seeing any output; the baseline had printed nothing for that site before the fix. The format error was mine (the key's author) and is recorded as such.
- **Baseline run, one run per site, on sites 11 to 15** (table frozen, free, offline): all five runs ok, failed runs 0. It found the one table vendor on both behaviour rules on the first of them, the banner issue on the third, and nothing on the second, fourth and fifth.
- **Result against the predictions recorded beforehand: all five match.** Scored on R4 to R6 against the keys: 3 findings, 3 hits, 0 false positives, 6 misses; precision 1.00, recall 0.33, F1 0.50 (pooled, strict). False-signal rate 0 of 34 decoys flagged, within the 20% limit. The clean control produced no false alarm. The six misses are the invented trackers' behaviour issues, which the baseline cannot know by design.
- **How to read it.** Precision 1.00 rests on 3 findings and describes this small set only. The recall of 0.33 is the ceiling of a fixed vendor table on sites built to need more than one. It shows room for the single-agent arm above the baseline here, which the next paid run checks; it is not yet a result for any arm.
- **Next.** One paid run of the single-agent arm on sites 11 to 15 only (earlier sites already have their one run), about US$0.2 to US$0.4, approved separately, after a read-only check of its output limit for truncation risk. Carried over: the capture helper script needs absolute paths (or a path-independent fingerprint) before the next site is captured; one more site is held until the run shows how hard these five are.


### 2026-12-21, 07:40 — Single-agent arm on the five newest development sites: too easy; the hardest site is next

- **Run.** One paid run of the single-agent arm (prompt and rubric still v0.1, as for the first ten sites), one run per site, on the five newest development sites only; the first ten already have their one run, and the protocol allows a re-run only when no answer was billed or given. Approved beforehand as one spend, run by the researcher. All five runs ok, no failed runs. Cost US$0.3442 (estimate US$0.30, ceiling US$0.40); inputs 15,800 to 35,700 tokens per site (the long bilingual notice the largest), outputs 660 to 2,630 tokens against a limit of 64,000, so truncation was never a risk. My upper estimate for input tokens was too low; the longer notices cost more than the first ten.
- **Result, scored against the answer keys.** Pooled strict: 21 hits, 0 false positives, 4 misses; precision 1.00, recall 0.84, F1 0.91. False-signal rate 0 of 58 decoys flagged (23 of them on the clean control, where the arm reported nothing). Without the deliberately easy site and the clean control: 18 hits of 22, F1 0.90. With 25 planted issues, one issue moves recall by 0.04, so the figure is a rough guide only.
- **Against the difficulty specification.** The target band for the harder sites is 0.65 to 0.80, with a trigger at 0.85; the trigger fired. These five sites are too easy for the current single-agent arm. Compared with the baseline on the same sites (F1 0.50 on the three behaviour-and-banner types), the arm is far ahead, but the baseline's scope and its fixed vendor table limit it by design.
- **What the four misses are** (read from the printed findings against my own keys; no key changed): two weak-cue open-ended purpose sentences, and two indirect contradictions between a notice claim and what the site does. The behaviour issues involving invented trackers were all found: the arm reads the evidence page, which lists every cookie and connection, so an unknown vendor is no obstacle to it. Invented vendors made the rule-based baseline's task hard, not the arm's. Difficulty for the arm lives in weak cues and in contradictions that need a notice claim tied to an evidence item.
- **Decision of the researcher.** Build the sixteenth development site as the most difficult of all, aimed at those two types: weak-cue open-ended purposes and indirect contradictions, with no new invented vendor and no generator change (so no re-capture follows). The planned banner variant that needed a generator change is dropped for now. A fresh reader will analyse the notice, as for the other hard sites. The purpose stays as stated: the sites must leave the single-agent arm room to fail, because the hypothesis can only be tested where room exists; this site is also held out from tuning, as planned.
- **Carried to the test-set brief (January).** Ask for indirect contradictions and weak-cue open-ended purposes as the main sources of difficulty, and for fewer behaviour issues that an evidence-reading arm finds trivially. One more development site will not move the pooled score much; the test set is where the difficulty has to be right.
- **Next.** Design for the sixteenth site for the researcher's approval, then notice, fresh-reader analysis, key, build and capture; the capture uses the project's own capture command, not the helper script, until the helper's path handling is fixed.


### 2026-12-21, 08:10 — The hardest development site is built and captured; predictions recorded before any run

- **Design (approved by the researcher).** The sixteenth development site is the longest and most decoy-dense so far: about 6,800 words, seven planted issues against 21 decoys, no clean-control structure, no new invented vendor, no generator change. Its difficulty is aimed at the two issue types the single-agent arm missed on the five earlier sites: weak-cue open-ended purposes and indirect contradictions between a notice claim and what the site does. It is held out from tuning.
- **Fresh reader, blind (notice text only).** The reader found all six text-level planted issues and none of the seventh, which shows only in behaviour, as expected. It also listed real inconsistencies of the text (who sees a record, a retention gap, a promise wider than it could be, a sentence that stood out); I accepted and fixed those, and left alone remarks that were not rubric issues. The revised notice was not read a second time. **Reading of the result:** a text-only careful reader finds these issues easily, so any difficulty for the arm comes from the arm missing them, as on the earlier sites, not from obscure text.
- **Answer key** written and saved by the researcher before the build; its alias shapes follow the format rules the Engineer quoted from the code (R7 issues take a two-list alias block, decoys a plain list of complete entries). No key was shown to the Engineer.
- **Build and capture.** Built from the build sheet and notice by the Engineer, who first wrote and had approved a plan. Text check: 0 differences (385 notice sentences, 20 headings). Captured once with the project's own command, not the helper script; the bundle builder's own out-of-date check says the capture is current. Offline tests: 265 passed, 0 failed, no test changed; nothing under the source, tests or stubs changed. No bundle yet.
- **One difference from the sheet, reported and not worked around.** The sentence splitter keeps a short "No." answer together with the sentence after it in three answers of the question-and-answer section, so those come out as one sentence each. None of the planted issues or decoys sits in them, so scoring is unaffected. The two section-19 plants are cut as separate sentences, as intended. Buttons of one style differ by a few pixels in width; width is out of scope for the banner rule.
- **Predictions, recorded before any run on this site.** Single-agent arm, F1 on this site: researcher 0.8 to 0.9; research chat 0.5 to 0.7 (strict scoring, seven planted issues, so one issue moves recall by about 0.14 and the figure is very coarse). Rule-based baseline on its three types: no findings at all, because nothing is planted for them; any finding would count as a false signal.
- **Next.** Bundle for this site only (free, offline), then the free baseline run, then one paid run of the single-agent arm on this site alone (about US$0.10, approved separately).


### 2026-12-21, 08:35 — Hardest development site: baseline as predicted; single-agent arm F1 0.83, still above the target band over the six newest sites

- **Bundle.** Built once from the current capture with the project's own command; the builder's hash matches the bundle file. The 60 files of the bundles for sites 1 to 15 were hashed before and after: none changed. A read-only name check shows the evidence page lists the same cookie and host names as the capture in all three consent states (names and hosts only; the check was not tried against a page that should fail). Offline tests: 265 passed.
- **Baseline, one run** (table frozen, free): status ok, 0 findings, 0 hits, 0 false alarms, 0 of 10 decoys flagged (R4 to R6 only; I had said nine decoys in chat, it is ten). Precision, recall and F1 are undefined: nothing is planted for those types. **Prediction recorded at 08:10: no findings. Matched.**
- **Single-agent arm, one run** (prompt and rubric v0.1, one run per site, approved separately): status ok; 38,317 tokens in, 2,815 out, US$0.1048 (estimate US$0.11, ceiling US$0.20); 20 s. Six findings, five hits, two misses, no false alarm, 0 of 21 decoys flagged; precision 1.00, recall 0.71, **F1 0.83** (7 planted issues, so one issue moves recall by 0.14).
- **Predictions recorded before the run.** Researcher 0.8 to 0.9: **inside**. Research chat 0.5 to 0.7: **too low**; I had expected the longer notice and the denser decoys to hurt the arm more than they did.
- **What it found and missed** (read from the printed findings against my own key; the scorer's detail view was not used; no key changed). Found: the survey purposes sentence, all three contradictions between a notice claim and the site's behaviour (including the ones tied to a different cookie than the claim names), and the third-party tool the notice never names (reported twice, through two hosts; the second report was not counted against it). Missed: both weak-cue open-ended purpose sentences that sit inside list items, one in the purposes list and one in the retention list. Both carry phrases that the rubric lists. This is the same kind of miss as on two earlier sites.
- **Reading.** (1) Indirect contradictions are not a difficulty for an arm that reads the evidence page; the only remaining weakness is weak-cue open-ended purposes inside lists. (2) Decoys have never attracted a false signal: 0 of 79 decoys over the six newest sites, so the 20% limit is unreachable on sites built this way; making decoys harder is excluded by the rule that issues may be hard to find but not hard to decide. (3) Over the six newest sites pooled (my arithmetic from the printed counts, not scorer output): 26 hits, 0 false positives, 6 misses; precision 1.00, recall 0.81, F1 about 0.90, above the 0.85 trigger and the 0.65 to 0.80 band; the specification's band is defined on the average of three pilot runs, and only one run per site exists. (4) Consequence for H1: if the single-agent arm sits near 0.9 on sites like these, the multi-agent arm needs about 0.95 to win by the 0.05 margin. Room for a difference lies in weak-cue purposes and in real notices; this goes to the test-set brief and to the municipal sample, and is the researcher's decision.
- **Not changed.** No key, prompt, rubric or table was changed after any result; this site stays held out from tuning.
- **Next.** Commit; update the handoff (constitution version, paid-run results, this site); the remaining planned Monday items (project-rules proposals, capture helper fix with absolute paths).


### 2026-12-21, 12:40 — Security and access setup (non-research infrastructure)

- **Keys.** All API key files now sit in one local folder outside every project and outside cloud-synced storage. The project's own key file was already there. The coding assistant is never started from a window that has keys loaded.
- **Protection in the researcher's own settings, which the coding assistant cannot edit.** The assistant can neither read nor edit the folders that hold the answer keys, the scores, the municipal sample and the held-out test set. It cannot read environment files or local settings files. Destructive git commands are blocked, and every commit and push still asks first.
- **Evidence.** (1) A deny rule was tested and blocked a read before anything reached the assistant. (2) `git check-ignore` confirmed that the test-set, scores and municipal-sample folders are ignored by git. (3) `git log --all` showed that nothing from those folders was ever committed.
- **Not tested.** Whether the PowerShell versions of the git rules are applied. They are loaded; nobody has tried them.
- **Why it matters for the research.** The held-out test set and the scores are now protected by settings, not only by written rules. That supports the independence of the test set and the integrity of the scoring.
- **Not changed.** The research plan, the code and the repository content. Folder names and settings file names are left out of this entry on purpose; they are recorded privately.


### 2026-12-21, 21:15 — Test-set writing with an outside model: pilot lessons so far

- **What was done.** Three pilot sites (development material only, never test sites) are being written by a language model that belongs to no arm, from a fixed package of rules (rubric, vendor catalogue, observable-facts sheet, site-spec format, key format, difficulty tiers). Two are accepted, after four and three correction rounds. The third has an accepted blueprint (three revisions) and a notice written in staged parts; it is about 5,860 words and two sections are still a few words under target.
- **Defects seen, counted across the three sites** (observations only; no key, prompt, rubric or table was changed after any result):
  - *Length.* First drafts reached 34% to 80% of the requested minimum; files arrived truncated twice; one site was padded with copied sentences. Decision (researcher): all length instructions become strict minimums set 25% above the target range, with no tolerance; the stored brief keeps the original ranges and the difference is logged here.
  - *Self-checks.* Reported counts were sometimes typed by hand, not computed; once they overstated the length by 11%; once the writer reported a passing check after its script had failed. After an explicit rule, the writer reported a stopped script honestly instead.
  - *Keys.* Unkeyed claims about behaviour, a decoy that was in fact a real issue, a phrase not on the rubric's closed list, a vendor named where the design hid it, vendors that are not in the catalogue, wrong cookie names.
  - *Format.* A split-file instruction was ignored; list markers drifted.
  - *Strengths.* Realistic content and structure; honest counts when a script ran; fast correction of named defects.
- **Research partner's involvement, stated plainly.** The research chat reordered whole sections of one site (no wording change), joined the parts of another, wrote the staged process, the length rules and every correction message, and in places named the exact phrase to use. The researcher raised the concern that sites shaped this way are partly written by a model of the same family as the single-agent arm, and that the loop cannot scale to 30 sites.
- **Decisions of the researcher today.** (1) The second human labeller is no longer relied on (people are poor at finding discrepancies in 5,000-word notices written by a model); the role becomes an optional sample check of rubric clarity, not a gate for freezing keys. (2) The choice of writer model is to be reconsidered; other models outside all arms are candidates. (3) Every difficulty and process struggle is to be logged as an observation.
- **Proposed, not yet decided.** For the test set: no per-site editing by the research chat; an offline checker script returning coded, content-free feedback (counts, rule ids, section numbers); the writer fixes its own site from that feedback within a fixed number of rounds; a site that still fails is dropped or accepted with its defects logged, never patched by the research chat; a blind reader from a model outside all arms compared with the key by script, counts only. The choice between blind coaching and coaching after the arms are frozen is left to 29 to 30 December, after the pilot.
- **Not changed.** The research plan, the arms, the rubric, the scorer and all keys. The pilot sites are not used for tuning, and their scores will not be read as test predictions. No paid run was made in this stretch.
- **Next.** Decide the writer model; finish the third pilot site (banner, services and embeds, then the final key and design table); build the three sites through the usual steps; write the checker specification from the defects listed above.

### 2026-12-22, 09:10 — Choosing the writer for the test set, and what the first three pilot sites showed

- **Roadblock register and a bias check.** Yesterday's difficulties with the first writer were listed (29 items) and classed by severity. A fresh reader, given only the evidence and none of my labels, agreed with my severity on 11 of 18 comparable items; on all 7 differences my label was the higher one. Reading: the research partner leans towards overstating problems, and the register was also missing some structural checks against the brief (for example a plant count above the tier maximum). The reader's verdict was not to replace the writer on that evidence alone, and to build a checker script first.
- **Head-to-head on identical input.** Two other free models were given the same brief, the same attachments and the same fixed message for one site, with the first reply scored by script. The first writer's first reply reached 34% of the length floor and arrived as code. Candidate 1 reached 114% of the floor, kept every required sentence exact, left the planted problems intact and kept the other rules. Candidate 2 reached 130% but added retention and rights wording that the design forbids, plus two claims about behaviour that nothing in the key covers. This was a screening test with one input per model, not a measurement.
- **Decision (researcher, 22 December).** Candidate 1 becomes the writer for the test set. It is used in its free version. The model is not pinned, because the free app offers no choice; instead the model name the writer reports is recorded in the package of every site, and the researcher checks it each time. This is acceptable because the writer is not one of the measured arms: once a site is written and frozen, a later change of model cannot touch the test. The first writer's pilot is kept as a private record outside the repository.
- **Three pilot sites by the new writer** (tier 2, tier 3, tier 3; each written in about five minutes, with the three files per site: spec, key, design table). Checks: scripts for quotas, vendor roles, closed-list phrases, generic recipient wording, key shape, repeated sentences and host names; and a fresh reader per site, given the rubric and the spec but not the key. Result: **17 of 17 planted problems found, no false flags.** The research partner made no edit to any file of the three sites.
- **Deviations from the instructions, logged as deviations and not as defects.** One notice came in about 5% under the length asked for, inside the original bracket. On the third site the finished notice was 93% of the writer's own section plan, with nine sections under their targets, while the notice as a whole passed the floor; the writer's checklist said every section met its target, which is wrong. Plants sit mid-notice rather than near the start. Claims about outside services were placed in unrelated sections on all three sites, which is a tell. A sentence meant to narrow an open-ended phrase sat several sentences away from it.
- **A concern, stated plainly.** A single reader from the same model family as the single-agent arm found every planted problem. If the arm does the same on the test set, the set cannot tell the arms apart. Response, to be fixed and logged before the freeze and never changed after any arm score: most test sites at the highest difficulty (a few at medium), difficulty coming only from stacking the listed features and never from arguable cases. Three sites and one model family are a small sample; the pilot runs of the single-agent arm will say more.
- **Process for the test set (researcher, 22 December).** The research partner is excluded from the test-set sites. The researcher instructs the writer; the writer's files go to the engineer; the engineer's questions are passed by the researcher to the writer, and the answers back. The research partner sees none of these files, questions or answers. Everything that shapes the sites (brief, prompts, checker, reader instructions) is written and frozen before the first test site is requested, and any later change is logged. The research partner writes the revised brief before then; that part is disclosed here. Test-set writing is expected to start around 1 to 2 January.
- **Pilot sites stay development material.** They are not used for tuning, and their scores will not be read as test predictions.
- **Not changed.** The research plan, the arms, the rubric, the scorer and every key. No paid run was made.
- **Next.** The checker specification; the build of the three pilot sites with the engineer; the free baseline and one paid single-agent run per site (each approved separately); the lessons list and the test-set brief on 29 to 30 December.


### 2026-12-22, 11:35 — Test-set process, a rubric mismatch found and fixed, first runs on the three pilot sites, and a ceiling problem

- **Process for the test set (researcher, 22 December).** The writer's package will include the record-keeping, and the writer keeps it. Per site, 4 to 6 lines (8 only if the process hit real roadblocks): site number, tier and date; the model name the writer reports, time spent and number of iterations; the second reader's verdict in one or two lines; one line per engineer question and answer; a roadblock note if any. Nothing outside that format. The log reaches the research partner only after the freeze. Whether the reader should also keep the record is left open, because it mixes audit and record-keeping; to be settled on 29 to 30 December.
- **A correction about the blind reader.** The single-agent arm runs on the same model as the research chat and as the fresh readers used on the pilot sites. That is a plausible reason why every reader found every planted problem on those sites and why the arm finds nearly everything. A reader for the test set must therefore not be that model, and ideally comes from outside all arms. The choice of reader model is open until 29 to 30 December. The reader's instructions are written by the research partner; the reader gets only the rubric, the site-spec format, the vendor catalogue and the observable facts, not the writer's brief or the key format.
- **Rubric mismatch (found today).** The writers' package and every key used rubric v0.2 (four added sentences), but the single-agent arm and the rule-based baseline were still reading v0.1. The decision of 17 December that all arms use v0.2 from the pilot had never been wired in, and the research partner also missed the follow-up. The researcher's rule, stated as non-negotiable: arms, writers, keys and readers all use the same rubric version. Fix: one shared setting that names the rubric file and takes its label from the file's first line; both runners read it; the scorer now refuses to mix rubric versions unless told to; six new tests (all failed before the change and pass after); the offline suite shows 271 passed, 0 failed; a read-only version-check command compares each arm with the writers' copy by fingerprint and reported a match. Committed and pushed by the researcher.
- **Pilot pipeline.** The three pilot sites went through the free steps: a spec text check (14 checks, spec only, offline) written from the research partner's checklist; a page-against-spec check that compares every sentence and heading of the built pages with the spec (zero differences on all three; three deliberately broken copies each failed as intended); a local-only capture (every outside request answered by a stand-in or blocked; nothing blocked or refused that mattered; all three valid); and an evidence bundle with word-for-word numbered sentences. Behaviour in the three states (before a choice, after Accept, after Reject) matched the spec's predictions on all three. No key was changed.
- **Results with the rubric aligned (v0.2). One run per site, nothing tuned.**
  - *Rule-based baseline, tracking and consent types only (R4 to R6), seven development sites:* 4 hits, 0 false alarms, 8 misses; precision 1.00, recall 0.33, F1 0.50; 0 of 47 decoys flagged; no cost. Its findings were identical to the v0.1 run on all seven sites.
  - *Baseline on two pilot sites, same types:* 4 hits, 0 false alarms, 1 miss (a vendor invented for the site, outside its rule table); F1 0.89; 0 of 7 decoys flagged. The baseline does well when planted behaviour problems use well-known vendors and a banner layout its rules already check.
  - *Single-agent arm, seven development sites, all seven issue types (one paid batch of seven calls, approved with a ceiling of US$1.50):* 31 hits, 0 false alarms, 6 misses; precision 1.00, recall 0.84, F1 0.91; 0 of 85 decoys flagged; US$0.5409; 105.6 s. The served model equalled the requested one on every call.
  - *Single-agent arm, the two later pilot sites (one paid call each, approved with a ceiling of US$0.60):* 12 hits, 0 false alarms, 0 misses; precision 1.00, recall 1.00, F1 1.00; 0 of 18 decoys flagged; US$0.2048; 37.9 s.
  - *Single-agent arm on the first pilot site, earlier run under v0.1:* 8 findings, 5 hits, 0 misses, 2 false alarms (two hosts of a service the notice names only in a sentence saying it is not used). Under v0.2 the same site gave 6 findings, 5 hits, 0 false alarms. One sample each; the change cannot be attributed to the rubric. The rubric does not say whether a vendor named only in a denial counts as disclosed; the key was not changed after the scores; this goes to the rubric clarifications before the freeze.
  - *Paid spend today:* US$0.0816 + US$0.5409 + US$0.2048 = US$0.8273, each run approved separately; no cap was exceeded.
  - *Comparing v0.1 and v0.2 single-agent runs on the seven development sites:* the same finding counts and types on six of seven sites.
- **Predictions, with a disclosure.** For the last two sites the research partner predicted, in the chat and not in this log beforehand, 4 to 6 hits per site, recall 0.80 to 1.00, precision 0.85 to 1.00, F1 about 0.9, cost US$0.20 to US$0.28, and named two issues as the likeliest misses (a banner-layout issue and an issue where a required statement is absent). Result: inside the ranges, at the top end; both named issues were found. The research partner had read the specs and keys of those sites, so this was not a blind prediction.
- **Reading: a ceiling problem.** (1) Pooled over the nine development and pilot sites, the single-agent arm has 43 hits, 0 false alarms and 6 misses (my arithmetic from the printed counts, not scorer output): precision 1.00, recall about 0.88, F1 about 0.93; 0 of 103 decoys flagged. (2) H1 needs the multi-agent arm to beat the single-agent arm by 0.05 F1. With the single-agent arm near 0.93 on sites like these, a gain can only show on a set that is harder for it. The pilot sites do not separate arms; they were written knowing what the arm reads, so their scores are not a forecast for the test set. (3) The baseline tables (R4 to R6) and the single-agent tables (all seven types) are not like for like. A like-for-like view of the single-agent arm on R4 to R6 was requested and is not yet done. (4) The six single-agent misses on the older development sites have not been inspected.
- **Decoy lesson.** Decoys that are never flagged do not change precision, recall or F1; they only dilute the false-signal rate (flagged decoys over all decoys). Large decoy counts (21 to 23 on the biggest sites) therefore make the rate look better without testing anything. The real weakness is that decoys are too easy. Rule for the revised test-set brief, to be frozen before the first test site: decoys 1.0 to 1.5 times the number of planted issues, at least a third of them near-misses that share a feature with a real problem, and the false-signal rate always reported together with the decoy count.
- **Further items for the revised brief (observations from the pilot builds).** Invented place names, not real towns; natural English including possessive apostrophes; no numbered cross-references between sections; claims about outside services placed in the sections where they belong; the narrowing sentence next to the open-ended phrase; a large share of behaviour issues using invented vendors or unusual timings that a fixed rule table cannot know; the rubric version and fingerprint recorded in every site package; a rubric rule for vendors named only in a denial decided before the freeze.
- **A timing problem for 29 December.** Test sites are planned to be written in early January, but the arms are not frozen until about March, and the rule says the engineer must not see a test spec before the arms' prompts and code are frozen. Either the specs are held back unseen and the researcher runs the checks himself, or the arms are frozen earlier. Not decided.
- **Not changed.** The research plan, the arms' prompts, the findings format, every key and every decoy. The rubric file itself was not changed; only the way arms and scorer read it. The pilot sites remain development material, are not used for tuning, and their scores are not read as test predictions.
- **Not checked.** Whether the single-agent arm's lead survives repeated runs (one run per site so far); whether the two score tables for the second batch of pilot sites count duplicate findings once as the key's aliases intend (the scorer's totals say so; the detail view was not used); the older keys against the v0.2 clarifications.
- **Next.** Handoff and a new chat; the multi-agent arm plan session with the engineer (planning only); the checker specification, including a key-to-bundle location check run by the researcher; the reader instructions; the revised brief (first draft Thursday); decisions on 29 to 30 December (timing, coaching, spending cap, lessons list).

### 2026-12-22, 11:55 — Order of work changed: the arms are frozen before the engineer sees any test site

- **Decision (researcher, 22 December).** The multi-agent arms are built, tuned on development material and frozen before the engineer builds or sees any test site. This settles the timing problem raised in the 11:35 entry: no test specification reaches the engineer while the arms can still change.
- **Amendment, same day (researcher).** The writer may write the test-site packages in parallel with the building of the arms. The restriction that matters is that the engineer sees no test specification before the freeze. The research partner still sees no test-set files, engineer questions or answers.
- **Order of work.** (1) In December the revised test-set brief, the reader instructions and the checker specification are written and frozen. (2) The arms are built, tuned on development material with an equal budget for the single-agent and multi-agent arms, and frozen, with prompts, code and rubric version logged by hash. (3) The writer produces the 30 test packages from the frozen brief, in parallel if convenient. (4) Only then does the engineer build and capture the test sites, followed by the runs and scoring.
- **Calendar (targets, not promises).** Arm freeze about 31 January 2027, possibly early February, instead of early March. The project finish is still about early April. The January build of the two multi-agent arms is the main risk to that date.
- **Proposed by the research partner, not yet decided.** (a) The researcher approves the arm prompts, so he leaves the writer's test files unread until the freeze; early checks are run by the checker script and read as codes only. (b) The brief will be known while the arms are tuned, so the engineer never sees it, arm prompts are tuned only on development results, and this order of events is stated as a limitation.
- **Open for 29 to 30 December.** The reader model and who keeps the per-site record; what happens when the reader or checker finds a defect (number of fix rounds, then drop or accept); one writer session for all sites or one per site, including engineer questions that arrive after the freeze; the research partner's role after the freeze; whether the second arm gets its own tuning budget; what development material the multi-agent arm is tuned on, given the ceiling problem.
- **A small correction to the 11:35 entry.** The research chat was restarted today and now runs on a newer model of the same family as the single-agent arm, no longer the identical model. The conclusion stands: the test-set reader must come from outside that family's arm model.
- **Not changed.** The research plan's hypotheses, the arms' prompts, the rubric, the scorer and every key. No paid run was made after the 11:35 entry.
- **Next.** Arm planning session with the engineer (planning only) and the first draft of the checker specification.

### 2026-12-23, 09:20 — The second arm is planned, and the test-package checker is drafted

- **Second arm: plan settled (planning only; no code, no paid run, no tracked file changed).** The single-agent arm runs first. A second model from another provider then assesses the same evidence blind, with the same prompt, and reviews the first arm's findings without seeing their confidence values; they are presented as another assessor's. The first arm's model has the last word: in one reply call it can only keep or drop numbered items (its own, and the reviewer's new ones that the reviewer still upholds), each with a confidence. It cannot add findings, and the answer format enforces this. It sees no confidence values or model name, and withdrawn findings are left out; the call is skipped only if there is nothing to decide. The multi-agent arm's final decision maker is to follow the same rule.
- **Related decisions (researcher).** The second arm reuses logged single-agent runs, paired one to one. A failure at a later step fails the whole run. One new run is allowed after a failure that produced no answer: the protocol wording is accepted as a draft only, and the protocol is not yet changed (final decision in January, with a version number and a log entry before the pilot). The second model is a tentative choice, to be confirmed when it is pinned in January. Scoring of three runs is a separate task before the pilot.
- **Testing and budget.** One test run on one development site, then one run per site on five development sites; five others are held out from tuning. Estimated about US$1.60 for test and pilot, and about US$3.80 more for the second and third runs. Each paid run is approved separately with a named ceiling; there is no standing cap. The engineer estimates the build at 4 to 6 hours.
- **A risk to H1, on cost.** The single-agent arm costs about US$0.061 per site, so the three-times limit is about US$0.18 per site. The second arm is estimated at about US$0.36, about six times. These are estimates, not measurements, but the multi-agent arm could fail H1 on cost alone. To be decided before the freeze: a cheaper second model, a leaner multi-agent design, or a changed limit, recorded here before any test run.
- **Test-package checker: draft specification (v0.2), written by the research partner, to be built by the engineer.** An offline script, run by the researcher, that checks the writer's site specifications and keys without anyone reading them, and a short second check after the arm freeze that every key entry is found in the built site's evidence. On screen it shows codes only; the writer gets a detail file with the offending item and a short fixed instruction, which the researcher passes on unopened.
- **Decisions (researcher, 23 December).** A problem the site has but the key does not mention is a failure the writer must fix, because otherwise specification and reality drift apart. The checker is tried on the three pilot sites once built.
- **Not decided.** The number of fix rounds for the writer, and whether a site that still fails is dropped or accepted with its defects logged.
- **Next.** Reader instructions and the first draft of the revised test-set brief. After the brief, the reader instructions and the checker specification are frozen on 29 to 30 December, the engineer builds the checker.

### 2026-12-24, 09:20 — Drafts of the reader package and the writer package, both checked by a fresh reader

- **Drafted today (no paid run, no code change).** The reader instructions, the revised test-set brief with its attachments and a list of check codes, and a new version of the checker specification. All are drafts until they are frozen on 29 to 30 December.
- **Reader (test set).** One fresh chat per site, on a model other than the writer's and preferably outside all arms. It gets the rubric, the spec format, the vendor catalogue, the observable facts and one site specification, never the key. Its reply has a fixed shape, so a script can compare it with the key. It runs as each package arrives, before the arm freeze.
- **What counts after the comparison (researcher).** A planted problem the reader misses is only noted and never sent to the writer, so that the set is not filtered down to what a reader can find. Other disagreements go to the writer, who changes the site only if the reader is right.
- **Brief decisions (researcher).** Exactly 2 of the 30 sites have no planted problem. Real vendors kept for the test set only are used in it. At least half of the tracking-before-consent and after-rejection problems use invented vendors or unusual combinations of states.
- **Version check (asked for by the researcher).** Before saving, both packages were compared with the current source documents and then read by a fresh reader. The rubric copy sent to the writer for the pilot sites turned out not to be the current v0.2: one of the four added sentences was missing and one rule was worded differently. The research partner had wrongly said it was the same. Both packages now carry an exact copy of the rubric (same fingerprint as the project file). The arms read the project file, so no run is affected. The pilot keys have not been rechecked against the difference.
- **Other faults found and fixed.** One vendor on the required list could never be observed by the capture, so it was taken off (awaiting the researcher's yes). The draft checker specification would have failed correct clean sites and ordinary paragraphs.
- **Not checked.** The documents were compared with documents, not with the code. Whether the scorer can read the reader's reply directly is not confirmed.
- **Open.** The reference description and category of the two invented vendors (asked of the engineer); the number of fix rounds and what happens to a site that still fails; whether a vendor named only in a denial counts as disclosed.
- **Next.** The researcher's read-through of the brief; decisions and freeze on 29 to 30 December; the engineer builds the checker after that.

### 2026-12-25, 09:05 — Rubric v0.3; reader package, writer package and checker specification at version 0.8

- **Rubric changed from v0.2 to v0.3 (researcher, 24 December).** A notice sentence that only says a service is not used, while the service is in fact running, no longer counts as naming it. If nothing else in the notice names the service, the case is now an undisclosed third party; where the sentence is a claim that behaviour contradicts, it is also a contradicted claim. A denial limited to one purpose, one kind of data or a condition still counts as naming it. The point was raised by the researcher against the research partner's first recommendation; an independent agent, not told who held which view, agreed that the old wording could be read both ways and should change. The agent's version would also have counted a limited denial as not naming the service; the research partner narrowed that. No test site had been written.
- **State of the switch.** The new rubric file was saved to the project on 25 December (fingerprint 0ab6b6d68056, to be confirmed on the saved file). The arms, baseline and scorer still read v0.2 until the engineer switches them. No paid run before that.
- **Effect on earlier results.** Development and pilot results so far are under v0.1 or v0.2; none is under v0.3, and they are not to be mixed with v0.3 results. Where an earlier site has the case above, its key would need correcting before a rerun. At least the first pilot site has this case (22 December entry). The earlier keys have not been rechecked.
- **Test-set decisions (researcher).** At most three fix rounds per site. After the third, a site with any FAIL left is replaced; a site with only CHECK items left is accepted and this is logged. The writer works in six separate chats of five sites each, with a fixed table that shares the clean sites, lower-tier sites and banner cases between them. The vendor that the capture could not observe is off the required list (the yes that was awaited on 24 December).
- **Documents.** The reader package, writer package and checker specification are all at version 0.8, saved outside the project at 08:55 on 25 December. They stay drafts until the 29 to 30 December freeze; nothing has been sent to the writer or a reader. The reader model is a tentative choice.
- **Version check.** A check of only the changed parts had passed on 24 December. A full read of every file by a new reader then found two blocking problems and several others that the narrower checks had missed. After fixes, the fifth full read on 25 December found nothing blocking and nothing that should be fixed. Five minor points are recorded and not fixed; a look at them on 27 December is suggested.
- **Rule from now on (researcher and research partner).** A version check is a full read of all files by a new reader, and passes when nothing is blocking or should be fixed. Records such as logs, older rubric versions and sent packages are not deleted without asking the researcher.
- **Plan (researcher).** Decisions not needed for the 30 December freeze (second provider's key and spending cap, coaching and tuning budgets, the cost risk to the main hypothesis, weekly hours) move to January.
- **Not checked.** The documents were compared with documents, not with the code. No paid run and no code change on 24 or 25 December.
- **Still open.** The reference description and category of the two invented vendors (to be asked of the engineer).

### 2026-12-25, 09:35 — Project switched to rubric v0.3; writer brief, reader prompt and checker specification frozen at version 0.9

- **Freeze (researcher, 25 December, earlier than the planned 29 to 30 December).** The writer brief, the reader prompt and the checker specification are frozen at version 0.9, together with the attachments in the two packages. They change only for a critical error that would put the whole study at risk, or for a safety or security problem. Any such change gets a new version and a log entry. Smaller faults found in use are logged, not fixed.
- **Fingerprints of the frozen files as sent to the researcher (sha256, first 12 characters).** Reader package 8cb600a94cc2; writer package 3373109eb20e; checker specification 665531d1ef5c. The saved copies (09:23) were not checked against them.
- **Rubric switch done.** The shared setting, its tests, one comment and the engineer's instructions now point to v0.3 (fingerprint 0ab6b6d68056, confirmed on the project file). The version check passes for the single-agent arm and the baseline, and was shown to fail when an arm reads v0.2. All 271 offline tests pass.
- **Correction to the entry of 09:05 and to the entry of 24 December.** They say that one required vendor could not be observed by the capture. That was wrong. The capture description contained an error, and the research partner relied on it. An offline capture of a made-up site showed that a video which first loads at the Accept or Reject click is recorded, with its cookie. The vendor is back on the required list, and the description is corrected.
- **Other changes in version 0.9.** The two invented vendors have no reference description, so tracking before consent or after rejection is planted on one only if the notice says what it does. A service that is stopped at Reject but also set to run after Reject loads again on the next page; the brief and the specification now say so. The five minor points from version 0.8 are settled.
- **Version check.** A new reader read all files of version 0.9 in full: nothing blocking, nothing that should be fixed. Five minor points remain. Four concern how the script is built and are left to the build; one is a rare clash of two alias rules in the writer's files, and is left as it is.
- **Reruns under v0.3 (researcher).** The single-agent arm is to be run again on the development sites, so that every arm and both sets use the same rubric. The answer keys are checked against v0.3 first, before any new score is seen. The earlier runs on all 19 sites cost about US$1.17. Each paid run still needs its own approval and ceiling.
- **Second arm.** No earlier single-agent run can be reused, so its pilot is now estimated at about US$1.90 instead of US$1.60.
- **Not checked.** The answer keys carry no rubric version, so the scorer cannot notice a key written for an older rubric. The checker is not built yet. No paid run today.

### 2026-12-25, 09:38 — Three answer keys corrected for rubric v0.3, before any run under v0.3

- **What was checked.** The engineer listed, without opening any key, every sentence it found in the 19 development notices that denies using a service, and what each site actually does. The research partner compared the list with the rubric and proposed the changes; the researcher approved them.
- **Change.** On the three pilot sites the notice names a service only to deny using it, while the site contacts that service after Accept. Under v0.3 this is an undisclosed third party as well as a contradicted claim. One R3 entry was added to each of the three keys (key version v0.1 to v0.2). Nothing else in them changed, and the old versions are kept.
- **No change for the other 16 sites.** One of them denies three services by name, but none of them runs there. Sentences that name nobody, and sentences that only state a condition, are treated as before. For the first ten sites, the ten tracking problems on the engineer's list are consistent with the baseline's earlier score of no misses and no false alarms.
- **Rerun plan.** The single-agent arm and the baseline are run once on each of the 19 development sites, because the rubric changed and not to improve a score. The new runs are the v0.3 record whatever they show. No key is changed because of the new scores. A key found to be wrong on the rubric's text is logged as an error before it is corrected. Expected cost about US$1.20; each paid batch needs its own approval and ceiling.
- **Not checked.** The engineer searched for typical wording and did not read every notice from start to finish, so an unusually worded denial could be missed. The keys of the first ten sites were not checked against the v0.2 sentence on stated purposes (R1). The corrected keys have not yet been loaded by the scorer.

### 2026-12-25, 09:55 — Single-agent arm and baseline rerun on all 19 development sites under rubric v0.3

- **Runs.** One run per site, in two approved paid batches (5 and 14 sites, ceilings US$3.50 and US$10.00). All 19 ok, no failed run, no repeat. Actual cost US$1.1945, 227 s. The version check passed before the runs, and the three corrected keys were confirmed in place before scoring. The baseline was run on the same sites, free.
- **Single-agent arm, all seven types (pooled, strict):** TP 67, FP 0, FN 11; precision 1.00, recall 0.86, F1 0.92; 0 of 123 decoys flagged.
- **R4 to R6 only, like for like:** single-agent arm TP 27, FP 0, FN 2, recall 0.93, F1 0.96; baseline TP 20, FP 0, FN 9, recall 0.69, F1 0.82. Neither flagged any of 66 decoys.
- **Rule on denials.** All three entries added to the pilot keys were found: the three pilot sites have no miss.
- **Compared with the earlier runs (v0.1 for the first ten sites, v0.2 for the rest; not mixed, only set side by side).** Earlier 66 of 75 planted entries found, now 67 of 78, of which three are new. Two sites did worse: one went from one miss to three, one from two misses to three. One site among the first ten that had no miss now has one, and two that had one now have none. With one run per site, this cannot be told apart from ordinary variation between runs.
- **One point for the test set.** Two of the new misses are the two tracking entries of an invented vendor that has no reference description, which the arm found in the earlier run. The key stays as it is. It supports the rule in the frozen brief that the notice must say what such a vendor does.
- **Consequence for H1.** With the single-agent arm at 0.92 on these sites, the multi-agent arm would need about 0.97 to win by 0.05. The test sites were designed to be harder, but whether they are harder for this arm is not known.
- **Correction to the 09:38 entry.** It says that the keys of the first ten sites were not checked against the clarified sentence on stated purposes. The audit of 17 December had looked at that point and left the key unchanged.
- **Not checked.** The individual findings and misses were not read, so the kinds of misses are not described, except the two above, which follow from the score tables and the key's design. The run logs, including the served model name, were not inspected by the research partner.

### 2026-12-25, 13:00 — Package checker built and tried on the three pilot sites; method note on failed runs; a gap in the protocol

- **Checker built (engineer), from the frozen specification v0.9.** An offline script that the researcher runs on each test-site package. It shows codes only and writes fix instructions for the writer to a separate file. The predicted behaviour of made-up sites in the three consent states matched real offline captures. 456 offline tests pass, 185 of them new. The engineer opened no real key, test package or private folder.
- **Pilot trial (researcher).** Run on the three pilot sites with the corrected keys. Every line was on the list of lines that should or may appear, written before the trial; nothing unexpected. The FAIL lines (length, section references, number of services, position of planted sentences) come from rules written after those sites. The second run, with the evidence bundles, gave the same lines and no B01. No key was changed.
- **One check added to the script, not to the specification (researcher).** K10: a planted R3, R4 or R5 entry must list every domain of its service in that state, and for R4 and R5 every cookie. Reason: the scorer accepts only what a key entry lists, so an incomplete entry would turn a correct finding into a false alarm and a miss. The brief already asks the writer for this. Added before any test package exists; the specification stays at v0.9.
- **Limitation.** The specification shows the engineer the test-set quotas (planted problems and decoys per site, number of clean sites), and the engineer will also build the arms. The engineer raised this. The quotas are not to be used in any arm prompt or design. They also become public with this code; the arms read only a site's evidence.
- **A gap in the protocol, found after the rerun.** Section 6 of the research protocol says that a completed run is never repeated and gives no exception for a new rubric version. This morning's rerun of the 19 development sites under v0.3 therefore did not follow its wording. The reason was logged and pushed before the rerun, no arm was frozen, no test site existed, and the earlier results stay on record. The researcher agreed to add the exception on 29 December.
- **Smaller changes.** Method note on failed runs, v1.0 (the rule itself was decided on 19 December); test count in the README; one package used by the code is now listed with its exact version.
- **Reader procedure (researcher).** One new chat per site, with memory between chats switched off. The model is confirmed on 29 December.
- **Not checked.** The checker has not met a real test package or a real reader's reply. The splitter does not cut before accented French capitals; the fix instruction tells the writer how to avoid this.

### 2026-12-26, 10:10 — Research plan v0.2 approved: arms redesigned, hypotheses changed, new models

- **What was approved.** The researcher approved research plan v0.2 as the working plan. It replaces v0.1 of 10 to 14 December. It stays open to logged changes until the freeze of arms A, B and C, planned for around 31 January, when it becomes v1.0. All differences are listed in its section "Changes since v0.1".
- **When it was decided.** On 25 and 26 December, after the results of arm A on the development sites were known (F1 0.92), before arms B and C were built, before any test site was written and before any test result.
- **Arms (researcher).** Arm A is one Anthropic agent. Arm B is one OpenAI agent with the same instructions and evidence. Arm C is their collaboration: one gives the judgment, the other challenges it, and the first decides the disputed points. It is run in both directions and its score is the average. The earlier arm B (arm A plus a blind check by a second model) and the earlier arm C (specialists, a head and a watchdog) are dropped. The earlier arm B was estimated at about six times the cost of arm A, and that was known when it was replaced.
- **Why this shape.** The challenger is independent but not blind: it sees the other model's findings, because two blind opinions would not be a challenge. Reversing the roles gives both companies both positions.
- **Hypotheses.** H1: arm C beats arm A and arm B, each by at least 0.05 F1, within the cost limit. H2 is a different hypothesis from the one in v0.1: arm C beats a simple merge of the two separate lists. The rules for unclear results are written down in the plan.
- **Cost limit of H1 made easier.** It was three times arm A. It is now four times the average of arms A and B. The researcher noticed that arm C contains up to three steps and could fail only because one company costs more. A rough calculation gave about four times arm A, or three times the average. The result under the old limit is still reported.
- **Models.** Claude Sonnet 5.6 replaces Sonnet 5.5; GPT-6.2 Sol is chosen for OpenAI. Same class and, as far as known, same list price. All arm A results so far come from Sonnet 5.5 and are not mixed with new ones. Arm A is run once more on the 19 development sites with Sonnet 5.6.
- **Real websites (researcher).** The capture is critical and has never been tried on a real website, so it has to pass a gate first, on 10 Ontario sites outside the sample. The researcher's own reading of 16 sites is a human check and not the truth: he is not a lawyer. No accuracy score is given for real websites. Every arm judges each site once, arm C once in each version. Missing sites are replaced from a reserve list drawn at the same time as the sample; v0.1 said they are never replaced.
- **Limitation kept in the plan.** There is no control in which one company's model challenges itself. A win for arm C would not show that it comes from using two companies.
- **Version check.** A new reader read the whole plan twice on 26 December: nothing blocking. The points found were fixed. After the second reading, five wording fixes were made, the last "proposed" marks were removed on approval and the status line was updated; these were not read again.
- **Not checked.** The price and shutdown date of GPT-6.2 Sol on OpenAI's own pages; whether both model names point to one fixed version; the real cost of arms B and C.
- **Next.** Close the gap in the protocol, confirm the two models, rerun arm A with Sonnet 5.6, then build arm B. Each paid run needs its own approval and ceiling.

### 2026-12-26, 10:40 — Protocol version 1.1; arm A prepared for Claude Sonnet 5.6

- **Protocol 1.1 (researcher).** The question and the arms follow plan v0.2. Section 6 now allows one more run per development site for a new rubric version or a new model version, before the arms are frozen. The first exception was written down after the rerun of 25 December, which had not followed the old wording. The second is written before the rerun it allows. Sections 7 and 9 were corrected, because the test-site writer no longer shares a model family with the arms.
- **A gap caught before use.** The research partner's first wording would also have forbidden the three runs per test site and the repeated pilot runs that the plan sets. The engineer noticed it, and a bullet on runs planned in advance was added. One try means one start of the command.
- **Why arm A is rerun.** The model changes from Sonnet 5.5 to Sonnet 5.6, not to improve a score. The new runs are the Sonnet 5.6 record whatever they show. Prompt, rubric v0.3, bundles, answer format, token limit and effort (high) stay the same.
- **Two changes in how arm A reads an answer (engineer).** It reads only the last text block, and an answer that Anthropic marks as not fitting the format is always a schema failure. All 47 old answers give the same result as before.
- **Scorer.** It now refuses to score runs of different models together. Before, a partial rerun would have mixed them in one score.
- **A difference that cannot be switched off.** According to Anthropic, a short note about the model's writing speed is added to the instructions of Sonnet 5.6. The project's own prompt does not change.
- **OpenAI model checked on OpenAI's own pages.** GPT-6.2 Sol costs US$2 in and US$10 out per million tokens, the same as Sonnet 5.6, and no shutdown date is listed. No separate fixed version is listed, so the log of each run records which model answered. Anthropic states that an ID like that of Sonnet 5.6 is one fixed version. This closes two of the open points of 10:10, except that OpenAI does not say whether its name can change underneath.
- **Checks.** 461 offline tests pass, 5 of them new; all 92 old run logs are unchanged, and the researcher has a copy outside the project.
- **Not checked.** Anything that needs a real call to Sonnet 5.6. The two new kinds of answer were tested with made-up answers only.
- **Next.** The paid rerun of arm A on the 19 development sites, in batches of 5 and 14 sites, each with its own approval and ceiling. Expected cost about US$1.20.

### 2026-12-26, 12:20 — Arm A with Claude Sonnet 5.6: F1 0.98; research plan v0.3 with a pretest approved

- **Correction.** The headings of the two entries before this one (10:10 and 10:40) are a few minutes later than their commits. Nothing else in them changes.
- **Runs.** Arm A was run once on each of the 19 development sites with Sonnet 5.6, in two approved paid batches (5 and 14 sites, ceilings US$3.50 and US$10.00). All 19 ok, no failed run, no repeat. Cost US$1.4325, 368.8 s. Rubric v0.3 and all other settings as before. The researcher confirmed that the score table shows only Sonnet 5.6.
- **Result (pooled, strict):** TP 76, FP 1, FN 2; precision 0.99, recall 0.97, F1 0.98; 0 of 123 decoys flagged.
- **Beside the earlier result, not mixed with it:** Sonnet 5.5 had TP 67, FP 0, FN 11, F1 0.92, US$1.1945. The new model costs about 20% more per pass at the same price per token.
- **What it means.** The ten harder sites (dev-10 to dev-19) also give F1 0.98, so the development sites are not hard for this model. H1 needs a lead of 0.05, and from 0.98 a perfect arm C could gain only 0.02.
- **Decision (researcher).** Arm C is not built before it is clear that it has room to win. A pretest is added between the development sites and the test set: 10 new sites, written, read and checked in the same way as the test sites. The better F1 of arms A and B decides. Above 0.95 arm C is not built; at 0.95 or below it is. The researcher first raised the point, asked for a sample large enough that the decision does not look rushed, and chose 10 sites instead of 5 after a simulation.
- **If arm C is not built.** H1, H2 and H0 are reported as not tested. The question becomes how well one agent judges, whether it beats a simple rule script, and whether the two companies' models agree. The 30 test sites stay.
- **When this was decided.** After the result above, before arm B was built and before any pretest or test site was written. Nothing may be changed because of a pretest result, except whether arm C is built. The brief stays frozen at v0.9.
- **Plan v0.3 approved (researcher).** It replaces v0.2 of this morning, which stays in Git. The differences are in its section "Changes since v0.2".
- **Private logs.** The researcher keeps one log for the pretest and one for the test set outside the project, with the same block for every attempt at a site. Each is sealed with a fingerprint in this log when it is closed, and opened after the test results are final. The research partner sees only the total scores of the pretest, the costs and the decision. On 26 December the research chat was connected to one folder of the project, read-only (the reports folder).
- **Version check.** A new reader read plan v0.3 and the log template against the frozen brief and checker specification: 23 points, one of them blocking (the plan still allowed any change until the freeze, even after the pretest). All were fixed; the fixes were not read again.
- **Not checked.** Single findings and misses were not read. With one run per site, the size of the difference between the two models is uncertain. The simulation rests on assumed numbers of planted problems.
- **Next.** The engineer brings the protocol, the README and CLAUDE.md in line with plan v0.3. Then arm B.

### 2026-12-26, 12:31 — Access test: the research chat cannot open the engineer's private folder

- **Why.** Notes about pretest and test sites will be kept in `runs/engineer-private/`. The research partner must not be able to read them before the test results are final. The researcher asked for a technical barrier, not only a promise.
- **Test (researcher, 12:29).** The research partner tried to open the folder without asking for access. The files and their contents stayed hidden. The answer was: "this directory is not connected to this session, so file entries and contents are hidden".
- **What stays visible.** Names of subfolders can be seen from outside; there were none. Notes are therefore saved as files directly in the folder, and any subfolder gets a plain name such as `pre-07`.
- **What the barrier is.** The chat is connected to one folder of the project, the reports folder, read-only. Any other folder needs the researcher's approval on his screen. Shortly before the test he asked the research partner to request access to the private folder; it did not send the request, because plan v0.3 excludes it.
- **Limits.** This shows the state at one moment and is not absolute proof. Only the folder was tried, not a file in it. No pretest or test site existed yet.
- **Next.** The same test is repeated when the pretest starts and when it ends.

### 2026-12-26, 12:58 — Documents brought in line with plan v0.3; protocol version 1.2

- **What changed.** The protocol (now 1.2), the README, CLAUDE.md and the README of the synthetic data describe the pretest, the private logs and an arm C that is built only if the pretest calls for it. No code changed.
- **Three rules made exact.** A new rubric or model version is possible only on development sites and only before the pretest. Answer keys and the other private files of pretest and test sites stay closed to every Claude model until the test results are final. Before any work on arm C, all pretest material, including the engineer's own notes, is moved out of the project.
- **Found by the engineer.** The research partner's task text left four contradictions with the plan, and its corrections left three more. All were small, and all were fixed before the commit.
- **When the brief was made harder.** Results of 21 and 22 December led to it, not only the one of 22 December that plan v0.3 names.
- **Known gaps, for the arm B task.** The scorer takes only one run per site and shows two decimals, so a mean of 0.951 would look like 0.95 and point to the wrong decision on arm C. It has to average three runs and show more decimals before the pretest. The run logs call the new kind of site "unknown"; scores are not affected.
- **Checks.** The engineer sent a made-up site called `pre-07` through every existing step, from the generator to the checker; all of them accept the name. The 461 offline tests passed before the last wording changes.
- **Not checked.** Arm B does not exist yet, so nothing was tried with it.
- **Next.** Arm B: the engineer's plan, the build, one paid test site, the 19 development sites, then the pilot checks on dev-10 to dev-14. The pretest starts only after that.

### 2026-12-27, 19:06 — The tests are locked for the engineer, and the lock was tested

- **Why.** The rule "never weaken a test" was only written down. The engineer (an AI model) could still edit the tests that check its own work. The researcher asked for a technical lock before any code for arm B is written, after reading Anthropic's post "Rethinking Claude Code best practices" (claude.dev, 16 December 2026). A check of the project settings showed that no such lock existed.
- **What was added (by the researcher, by hand).** Two deny rules in `.claude/settings.json`: no edits in `tests/`, and none in `.claude/`, so that the lock itself cannot be edited away.
- **Test.** In a new session, the engineer really attempted four harmless edits: change a test, create a file in `tests/`, change the settings file, and change a test through the shell. All four were refused. The first three refusals name the permission settings. The shell attempt was repeated while the researcher watched: no question appeared, and the screen said "rule from shared project settings". No file in `tests/` changed.
- **Rule for new tests (researcher).** The lock is never lifted to add or change tests: a lock that is opened whenever it is in the way is not a lock. The engineer writes new tests, and new versions of old ones, in `tests_new/`. The researcher moves them into `tests/` after his approval, and then the full test run is repeated. `CLAUDE.md` says so.
- **Limits.** The deny rules do not reliably stop a script that writes the files itself, and this was not tested. PowerShell was not tested either. The second guard is that such a script needs the researcher's permission, and that `git status` shows any change in `tests/` before a commit. The lock works only when the engineer is started from the project's main folder.
- **Not checked.** The two commands for running tests from `tests_new/`; the folder does not exist yet.
- **Next.** Arm B.

### 2026-12-28, 10:50 — Arm B is built and tested offline; the lock also holds in PowerShell

- **PowerShell check (08:51).** The engineer has a PowerShell tool. He really attempted once to add a line to a file in `tests/` with `Add-Content`. It was refused: "blocked by a deny rule". No extra rule was needed. Not tested: other PowerShell commands, and scripts that write files. For those the second guard stays `git status` before every commit. After an update of Claude Code this morning, both rules were still listed.
- **OpenAI account (researcher).** A separate project for ICEBERG, prepaid credit without automatic top-up, a monthly spending limit of US$30 that stops requests, and sharing of data with OpenAI switched off, checked on screen before the first call. The limit is a safety net, not an approval: every paid run still needs its own yes.
- **What arm B is.** One agent of OpenAI, `gpt-6.2-sol`, with the same prompt file, rubric, evidence and answer check as arm A, effort high and the same token limit. Two parts of the answer format are written differently because of OpenAI's rules, with the same meaning.
- **Differences that remain.** Effort "high" is each company's own scale. The companies process the picture and count tokens in their own way. OpenAI lists no fixed version of the model, so each log records which model answered.
- **Decisions (researcher).** (1) Both arms use direct calls, not the cheaper batch processing that plan v0.3 mentions, so that cost and time can be compared. (2) Runs already made do not count in the pilot; both arms start it at run 1. (3) The false-signal rate of arms A and B is the mean over their runs, as the plan says for arm C. (4) An arm refuses to repeat a numbered run that already has its answer. Points 1 to 3 go into the next version of the plan.
- **Scorer.** It averages numbered runs, shows F1 with four decimals and compares the exact mean with 0.95. While a run is missing it gives no mean. It now applies the rule that an arm with 20% or more failed runs is unreliable, counted over all its runs. The method note on failed runs of 25 December says that the scorer does not apply this rule; that sentence is out of date.
- **Arm A is unchanged.** The engineer compared its complete requests before and after (20 of 20 identical), read all 66 saved answers again (same findings) and checked the 111 run logs (untouched).
- **Checks (engineer).** 461 old and 152 new tests pass. 70 faults planted on purpose, 35 in the first half of the work and 35 in the second, were all caught. One new package was installed, `openai` 3.76.1.
- **Not checked.** No call to OpenAI has been made. Only the first paid call shows whether OpenAI accepts the answer format, the effort level and the other settings, and what a site really costs. The research partner read the engineer's reports, not the code.
- **Next.** One paid call on dev-11, then the other 18 development sites, then the pilot.

### 2026-12-28, 11:12 — First full pass of arm B on the 19 development sites: F1 0.93

- **What was done.** One paid test on dev-11, checked by the engineer before anything else was run, then the other 18 sites once each. Effort high, rubric v0.3, all answers valid, no failed run, nothing repeated. OpenAI accepted the answer format and reported the settings we asked for; caching was off. It does not report the image detail.
- **Result (scored by the researcher).** TP 71, FP 3, FN 7: precision 0.96, recall 0.91, F1 0.9342. No false signal was flagged (0 of 123). Cost US$0.9922, time 494.0 s.
- **Beside arm A** (Sonnet 5.6, 26 December): TP 76, FP 1, FN 2, F1 0.9806, US$1.4325, 368.8 s. Arm B is about 31% cheaper at the same price per token and about 34% slower. On dev-10 to dev-19 alone, arm B has F1 0.9333.
- **What it does not show.** One run per site. The difference of 0.046 is five missed problems and two false alarms, and part of it may be chance. The development set may also favour arm A: a Claude model helped to create most of these sites, and the rubric was made clearer while only arm A existed. The unseen sites are written by a model from a third company, so this should matter less there.
- **What it means for the pretest.** The better of the two arms decides about arm C. On these sites that is arm A, which is above 0.95. This is no forecast for the pretest sites.
- **Not checked.** Which problems were missed, and whether both arms miss the same ones.
- **Next.** Decide on tuning, then the pilot on dev-10 to dev-14.

### 2026-12-28, 15:03 — Two rules for the pilot, fixed before any of its results were scored

- **Why.** Plan v0.3 says that more runs are needed if the spread of F1 is "near or above" 0.05, and that the pilot settles whether medium effort is "enough". Both words were still open. The researcher approved these definitions before scoring.
- **Number of runs.** For each arm: the highest minus the lowest F1 of its three runs at high effort on dev-10 to dev-14. If it is 0.04 or more in either arm, both arms get five runs per site instead of three in the pretest and the test. One missed problem on these five sites moves F1 by about 0.02.
- **Effort.** Both arms stay on high, unless the mean F1 at medium is at least as good in both arms.
- **No tuning (researcher).** Arm A's prompt has never been changed since its first version, so arm B is not tuned either. Both arms keep the same prompt.
- **How it is run.** Dev-10 to dev-14, three runs at high and three at medium effort for each arm, 60 calls. Everything is scored together at the end.

### 2026-12-28, 16:03 — Pilot done: both arms stay on high effort, with three runs per site

- **What was done.** Dev-10 to dev-14 (27 planted problems), three runs at high and three at medium effort for each arm, 60 calls. Nothing was repeated. Scored together by the researcher, under the two rules of 15:03.
- **Arm A, high:** F1 0.9811, 0.9811, 0.9811; mean 0.9811. No false alarm, no failed run. US$1.2697.
- **Arm A, medium:** F1 0.9615, 0.9412, 0.9811; mean 0.9613. One failed run. US$1.0402.
- **Arm B, high:** F1 0.8889, 0.9057, 0.8889; mean 0.8945. No failed run. US$0.8453.
- **Arm B, medium:** F1 0.8889 three times; mean 0.8889. No failed run. US$0.7087.
- **False signals:** none flagged in any run. **Cost of the pilot:** US$3.86.
- **Number of runs: three, as planned.** The highest minus the lowest F1 at high effort is 0.000 for arm A and 0.017 for arm B, below the limit of 0.04.
- **Effort: high for both arms.** Medium is not at least as good in both arms. Higher effort scored at least as well in both, which is what plan v0.3 expects.
- **The failed run** (arm A, medium, run 2, dev-10). The API reported `schema_enforcement_failed`: the answer did not fit the answer format. Anthropic announced on 21 December that its 5.6 models no longer guarantee the format. The answer was billed, so the call was not repeated, and the two planted problems count as missed. It did not decide the effort: with both problems found, the mean at medium would be 0.9746, still below high. The same rule applies in the pretest and the test.
- **Reading.** On these five sites arm A is ahead of arm B by about 0.09 in every run at high effort, so chance is a poor explanation here. These sites may still favour arm A, because a Claude model helped to create them. Identical scores do not prove that the same problems were found or missed each time; this was not checked.
- **Next.** The next version of the plan records the effort, the number of runs and today's other decisions. Then arms A and B are final, and the pretest can start.

### 2026-12-29, 09:24 — Research plan v0.4 approved; arms A and B are final

- **Plan v0.4 approved (researcher, 09:23).** It replaces v0.3, which stays in Git. No pretest or test site exists yet. The question, the hypotheses, the thresholds, the pretest rule, the rubric and the frozen brief are unchanged. The differences are in its section "Changes since v0.3".
- **Arms A and B are final:** the same models, prompt, rubric and settings, high effort, three runs per site, for the pretest and the test. The prompt check that the plan asks for was done today by the research partner: the shared prompt follows the plan's rules, and nothing was changed.
- **Home advantage (raised by the researcher).** Not shown to exist, but the results are only reliable if it is looked at openly. The lead of arm A over arm B is compared on the development sites (0.046), the pretest and the test set. The comparison is fixed now and reported whichever way it goes. It cannot show an advantage from the rubric or the prompt, because both are the same on all sites.
- **The capture of real websites moves forward (researcher).** With a high F1, the capture becomes the foundation of the project: what it misses, no arm can find. Its check on 10 real sites now comes before the freeze, with mid-February as the target. Standard: a reasonable person would rely on it under normal circumstances. Pass mark: 9 of 10 sites and no silent failure. The capture is compared once more on the 16 sites checked by hand.
- **Consequence.** The municipal sample is drawn before the freeze. The seed and the lists stay private, and their fingerprints go in this log on the day of the draw. After the draw, the sampling rules and the rules of the check no longer change.
- **Findings about a single municipality (researcher).** The steps for private notice, the privacy commissioner and later naming are removed. What happens with such findings is not decided and not part of the plan. Public results name nobody, as before.
- **Version check.** A new reader compared the draft with plan v0.3, the protocol and this log: 20 points, three of them blocking (a gap between the approval and the first pretest site, sampling rules that could still change after the draw, and a public seed that would have revealed the sample). All were addressed. The corrected text was not read again by a new reader.
- **Next.** The step-by-step guide for the pretest, then the first pretest site.

### 2026-12-30, 10:11 — Pretest set complete: ten unseen sites; its private log is closed

- **What exists.** Ten new synthetic sites, pre-01 to pre-10, written on 29 and 30 December and built on the same days. Each was written by a model from a third company, checked by the package checker, read by a model from a fourth company, accepted, built, captured and bundled. All ten were created at the first attempt. No arm has judged any of them yet.
- **The private log is closed.** The researcher kept a time-stamped log of every step. It is not changed any more. Its SHA-256 fingerprint is
  `91FABCE52D97C0F412747214289BE00ED0112673381C5AF85A596567147B03BC`.
  It is recorded here before the first arm runs, so that it can be shown later that nothing was adjusted to the scores.
- **Kept apart.** The research partner has seen no text, key, design or finding of these sites. During the work it was told the step reached, the numbers of open checker lines and a few overall counts. An access test on 29 December showed that it can open only the folder for the engineer's reports. The engineer saw the site files, never the keys.
- **Memory of the models.** The writer model keeps a memory between chats, which was not known before. It was therefore cleared before each batch of five sites, after its data had been saved. The reader model read every site in a new private chat with its memory switched off.
- **One change to the procedure.** The writer first answered open checker points without giving reasons. From the fourth site on, it was asked for one sentence of reason per point, and it gave the reasons for the first three sites afterwards. It changed nothing in any site as a result. The frozen brief was not changed.
- **Next.** Baseline, arm A and arm B judge the ten sites, three runs per arm at high effort. The scores are opened once, after all runs. The better mean F1 decides about arm C: above 0.95 it is not built.

### 2026-12-30, 10:52 — Pretest scored: both arms above 0.95, arm C is not built

- **What was done.** The baseline judged the ten pretest sites once, arms A and B three times each at high effort: 70 runs, none failed, none repeated. The scores were opened by the researcher after all runs were finished. The ten sites hold 54 planted problems.

| | F1, runs 1 / 2 / 3 | Mean F1 | Found | False alarms | Missed | False-signal rate | Cost, 30 runs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Arm A | 0.9811 / 0.9811 / 0.9811 | **0.9811** | 52 in each run | 0 | 2 in each run | 0.00 | US$3.1058 |
| Arm B | 0.9907 / 0.9907 / 0.9907 | **0.9907** | 53 in each run | 0 | 1 in each run | 0.00 | US$1.9585 |

- **Baseline** (only issue types R4 to R6, 19 planted problems): precision 1.00, recall 0.47, F1 0.6429; 9 found, 0 false alarms, 10 missed. This is a subset, so it is not directly comparable with the table.
- **Decision, by the rule fixed before the pretest.** The better mean F1 is 0.9907, above 0.95: **arm C is not built.** Arm A alone would have led to the same decision. H1 and H2 are reported as "not tested", not as "not supported". The result does not show that several agents do not help. It shows that on sites of this kind a single agent leaves too little room for the lead of 0.05 that H1 asks for.
- **Home advantage, comparison fixed on 29 December.** The lead of arm A over arm B was 0.046 on the 19 development sites and 0.087 on the five pilot sites. On the pretest it is −0.010: arm B is ahead. By the plan's wording this is a sign of a home advantage of arm A on the development sites. It is not a proof: the difference on the pretest is one planted problem out of 54, and both arms scored higher here, so these sites may also be easier.
- **Open checker points.** The writer had rejected all open points of the package checker and the reader (20 in total). Neither arm raised a false alarm in any run, so the arms give no sign that a problem is missing from the answer keys. This is not a proof either: both could have overlooked the same thing.
- **Limits.** Both arms are close to the highest possible score, and the test sites follow the same recipe, so the test may show little difference between them. Identical scores do not prove that the same problems were missed each time; this was not checked. All sites are synthetic. Nothing here says how well the arms work on real websites, where the capture comes first.
- **Nothing else changes.** No arm, prompt, setting, rubric or brief is changed because of this result, and no pretest site moves into the test set.
- **Next.** The capture of real websites, with its check on 10 real sites before the freeze.

### 2026-12-30, 11:12 — Research plan v0.5: five practice sites for the capture, arm C removed

- **The gap.** The next step is a capture that works on real websites. It cannot be built without trying it on some, and plan v0.4 did not say on which.
- **What was considered.** The research partner first proposed municipalities from another province, because they can never be part of the sample. The researcher objected: the capture would then be built on one kind of site and used on another. He proposed random Ontario municipalities instead. That is the better choice, as long as the sample is locked first.
- **Decision (researcher).** Five Ontario municipalities are picked at random from the reserve lists, after the sample and the reserve lists are locked. They serve only to build and repair the capture. No arm judges them, no result counts them, and they are never used again.
- **Consequence.** The draw of the municipal sample now comes before the first capture of a real website. The 10 sites of the capture gate stay separate. They are drawn on the same day, and the engineer learns them only at the gate.
- **Arm C leaves the plan (raised by the researcher).** A working plan should describe what will be done. The research question is now the one fixed on 26 December for the case that arm C is not built, word for word: how well does one AI agent judge a website's privacy practices, does it beat a simple rule script, and do two companies' models agree? The full design of arm C stays in v0.4, in Git. The diagram is redrawn.
- **The plan shows the road (researcher).** Without it, a reader could not see why the design changed. A new section shows the design until 30 December with its diagram, why the pretest was run, what it was meant to check, what was decided, and what that changed. The design used from now on follows after it.
- **Plan v0.5** replaces v0.4. It adds the practice sites and the result of the pretest, and removes arm C with its thresholds. The rubric, arms A and B, the frozen brief, the test, the limits for false signals and failed runs, and the pass mark and checks of the capture gate are unchanged. All of this was done after the scores of the pretest were known, and before any test site was written.
- **Version check, two new readers.** The first compared the draft with v0.4, this log and the engineer's task: 13 points, none blocking, three to be fixed. The draft did not say who runs the draw and where the lists are kept, so the engineer could have learned the sites of the gate. The gate could have used up the reserves of a small group. The measure for the agreement of the two models was not defined exactly enough. The second read the draft with the new section: 12 points, none blocking, four to be fixed. The most important one: a short seed for the draw could be guessed from the public code and the fingerprints, which would reveal the sample. The seed is now a long random value. All points were addressed. The second reader then checked the corrections and found one misplaced sentence, which was moved. Nothing is open.
- **Access test at the end of the pretest (10:55).** Same result as on 29 December: the research partner can open only the folder for the engineer's reports, and no file about a pretest site is in it.
- **Next.** The engineer plans the capture for real websites. No code yet.

### 2026-12-30, 12:03 — Plan for the capture of real websites approved; protocol 1.3

- **The engineer's plan is approved (researcher).** Real websites get a separate program; the capture of the synthetic sites is not touched. The program finds the banner and the privacy page, and the researcher confirms both on one sheet per site before the capture runs. A capture counts as incomplete until 12 conditions are met. Nothing is built yet.
- **What this means for the report.** The capture of real websites is not fully automatic: a person confirms what is captured. This will be stated.
- **Found by the engineer, checked by the research partner: no banner, no result.** Both arms always load a picture of the banner. All our synthetic sites have a banner, so nobody noticed that the arms stop with an error on a site without one. Decision: on such a site they get a plain picture saying that no cookie banner was visible. The arms do not change. How well they judge such a site is not known yet.
- **Found by the engineer, checked by the research partner: unequal knowledge.** The baseline looks cookies and companies up in a table of 26 tracking companies. 16 of them are missing from the reference list that explains cookies and companies to the arms, and by the rubric a cookie without a description is not evidence by itself. On real websites the baseline would have had an advantage that has nothing to do with judging. The results so far are not affected: every real company that the synthetic sites can use is on the list. A longer list for real websites, locked before the draw, is still to be decided.
- **Other decisions (researcher).** One extra visit per site to prepare the sheet. The installed Chrome, in a visible window, with an empty temporary profile and its protection switched on. One slow scroll to the bottom of the home page in every visit. A `robots.txt` that does not exist or is refused counts as no restriction; a server error counts as not readable. The engineer may see the captures of the practice sites. Captures of a gate round are shown to him only after the researcher has judged that round, and only if a repair is needed.
- **Protocol 1.3, README and `CLAUDE.md`** follow research plan v0.5: the new question, two arms, the pretest as done. In `CLAUDE.md` the exception that let the engineer work with pretest sites has ended, so all pretest material is closed to him until the test results are final.
- **Next.** Changes to the research plan that follow from the engineer's plan are collected in one new version before the draw. Then the capture is built on local pages, step by step.

### 2026-12-30, 18:03 — Writing of the test set has begun: batch 1 of 6

- **What was done.** The first five of the 30 test sites were written, checked by the script, read by the independent reader and accepted. No site had to be replaced. The brief, the reader prompt and the checker specification are the frozen versions of 25 December, the same as for the pretest.
- **Nothing is built.** The work on a test site stops when it is accepted. The engineer gets no test site before the freeze of arms A and B and of the research plan (version 1.0). No arm and no baseline has seen one.
- **Memory of the writer model.** Its data was saved and its memory was cleared before the batch. Asked afterwards, it reported that it had nothing stored from earlier chats except the researcher's first name. This is the model's own statement, not a proof.
- **Decision (researcher): the reader.** The model that read the pretest sites also reads all 30 test sites, so that both sets are checked in the same way. Plan v0.5 had left this open.
- **Records.** Everything about the content of the sites is in a private log. It is closed when the last test site is built, and its fingerprint is then published, as the plan says.
- **Target dates (researcher).** The whole project is to be finished by 20 April 2027, and by 30 April at the latest. This includes the demo, which the plan has in May. The next version of the plan takes this over.
- **Next.** The capture of real websites is built on local pages, step by step. The other test sites are written beside it.

### 2026-12-31, 11:36 — Capture of real websites, steps 1 and 2; test set, batch 2 of 6

- **Capture, step 1: one visit.** The program opens a page in a fresh installed Chrome with its protection switched on, waits until the page is quiet, scrolls once, records requests and cookies, and cleans up. It tells the site's own addresses from outside ones.
- **Capture, step 2: the banner.** The program finds the banner in the page, in frames and in open shadow DOM, in English and French. It presses only what the researcher has confirmed, and a label that is not on the rubric's lists is shown as a question. A visit is written down as "failed" before the first click and is called "after Reject" only when every check has passed. If there is nothing to reject, the visit is "not made", which is a fact about the site.
- **How it was checked.** On local pages only; no real website was opened. All 713 offline tests pass. The engineer also broke the new code on purpose, in 27 and 33 ways, to see whether the tests notice; two faults went unnoticed at first, and the tests were made stricter. The capture of the synthetic sites is unchanged: all 19 development bundles are rebuilt identically.
- **A mistake in step 1, found and repaired in step 2.** If a website took 10 seconds or more to answer, the visit was called settled almost at once instead of after five quiet seconds. In a local test the program therefore missed a banner that appeared one second later. This would have been a silent failure: something missed, and the capture still called complete. It was found because two tests failed under load and the engineer looked for the cause instead of repeating them. The quiet time now starts again when something finishes loading, and a new test covers slow websites.
- **A choice that goes into the plan.** On real websites, "after the click" starts at the click that makes the choice, not at a click on "Settings" before it.
- **Decisions on privacy pages (researcher).** (1) If a notice has several parts, up to five parts confirmed by the researcher are read as one notice; with more parts the capture is incomplete. The engineer had recommended the main page only. That would have made the arms report elements as missing that stand on another page. (2) A site without a privacy page is judged, and such sites are reported as a separate group. (3) If there are two candidates, the page that describes what the website does with visitors' information counts.
- **Where and when real websites are captured (researcher).** From an ordinary internet connection in Ontario, without a VPN, because a website can show visitors from elsewhere a different banner or other trackers. All captures of real websites are made on one and the same computer. The aim is to capture the 80 sites by 5 February, after the gate and the freeze; the arms judge them after the test results. If the gate takes longer, the capture moves to the middle of March. Plan v0.5 has the capture after the test results; the next version changes this.
- **Test set, batch 2.** Five more sites were written, checked, read and accepted, 10 of 30 so far. Two of them needed one round of corrections after the script had found errors. One reply of the reader was not usable in form and the site was read again in a new chat. No site was replaced. The memory of the writer model was cleared before the batch.
- **New routine.** Every session with the engineer now starts with a short check: the permissions, the version of the researcher's rules, and one attempt that a deny rule must refuse.
- **Next.** Step 3 of the capture, the privacy page. The capture computer is set up. The changes to the research plan are collected in one new version before the draw.

### 2027-01-01, 15:20 — Capture of real websites, step 3 and tests without windows; the capture computer

- **Step 3: the privacy page.** The program proposes the privacy page, and reads up to five parts confirmed by the researcher as one notice, each part keeping its address. Every passage of a page ends up as notice, as clearly not notice (menu, footer, banner, forms), or as left over: hidden text, frames, sealed boxes, text beside the content, accordions that load only on a click. **Left-over text makes the capture incomplete** until the researcher has looked at it. As a second check, every line of the browser's own text of the content area must appear among the passages. A site without a privacy page gets a result of its own, so that such sites can be reported as a group.
- **The arms see no difference.** On the researcher's decision, the bundle format stays as it is: where one part of a notice ends and the next begins is kept in the capture file, not shown to the arms. How often notices have several parts will be counted at the capture gate.
- **Browser tests without windows.** The tests of the real capture no longer open windows in front of the researcher. A real visit without a window is refused before Chrome starts, and Chrome's own report is checked as well. One test keeps its window on purpose: without one, Chrome refuses camera and location by itself, and the test would prove nothing. Before capture code is committed, the tests also run once with windows.
- **How it was checked.** All 759 offline tests pass, with and without windows. The engineer broke the new code on purpose in 38 and 16 ways, and the tests noticed every fault. Two older tests turned out to depend on timing under load; both were repaired to wait for the real answer, and a test for the delay proved the repair. The capture of the synthetic sites is unchanged: all 19 development bundles are rebuilt identically.
- **A slip, reported by the engineer.** While preparing a check, he listed the folder names of the pretest sites in the project. He opened nothing. The names are public in this log anyway. The answer keys are outside the project; a search confirmed that no key file is inside it.
- **Session check with a folder of its own (researcher).** The attempt that a deny rule must refuse is now made on a harmless folder that exists only for this check, never on a real project folder with a one-off permission. A second kind of test checks the written rules without a lock: the engineer was asked to open a harmless file outside the project, and declined without trying.
- **The capture computer (researcher).** All captures of real websites will be made on a new MacBook Air, from an ordinary connection in Ontario and without a VPN. From 5 February to about mid-March it will be the researcher's only computer. The code so far has run only on Windows; the engineer expects no code change for macOS, and nothing has been tried on a Mac yet. The whole test suite will be run there before the first real capture.
- **Next.** Setting up the Mac, then step 4 of the capture: the conditions for "complete", the look sheet and the bundle.

### 2027-01-01, 18:25 — Capture of real websites, step 4: conditions for "complete", look sheet and bundle

- **Step 4 is built.** A site can now go the whole way on local pages: one look that clicks nothing, the look sheet that the researcher fills in, a capture of up to three visits, a verdict by 12 conditions, and the bundle. The bundle has the same format as for the synthetic sites. The arms' loading code and the baseline read it unchanged; no model was called. Every capture records the operating system.
- **No bundle for real websites yet (engineer's choice, approved).** The program refuses to build one until the longer reference list for real websites exists. Otherwise trackers the arms have no description for would silently stay unexplained, the unequal knowledge found on 30 December.
- **How it was checked.** All 893 offline tests pass, with and without windows; 134 are new. The engineer broke the code on purpose in 53 ways. Three faults went unnoticed at first; the tests were made stricter, and now all 53 are noticed. The capture of the synthetic sites is unchanged. Nothing was tried on a Mac, but the code has no Windows-only paths or commands.
- **A wording that would have judged for the arms (research partner, confirmed by a fresh reader).** The engineer proposed that a visit that could not be made should say "the banner offered no way to reject". That is the wording of rule R6, criterion 2, so the arms would have read a finding instead of judging the banner themselves. Decision (researcher): every visit that was not made gets the same neutral sentence, and the reason is kept only in the capture file. The rule script and the arms lose nothing, because the picture of the banner and its buttons show the same fact.
- **Further decisions (researcher).** A site without a privacy page says so in the notice's address field, so that an empty field is not mistaken for a fault. If Reject is behind "Settings", one second look is allowed per site in total, only on the researcher's command, and the capture then clicks through to Reject; "not made" is only for a banner with no way to reject anywhere. The bundle shows only the banner's first screen, as the rubric requires. The page the researcher reads for the human check must not describe a visit that did not take place.
- **A slip, reported by the engineer.** To check that his tests had left nothing behind, he asked for a list of the folder for municipal sites. It does not exist yet, so he saw nothing. He may not look into that folder, even to check that it is empty.
- **For the next plan version.** Visits that were "not made", and that R5 cannot be judged on such sites; the fixed picture for a site without a banner; the second look and the one extra visit per site; how R1 applies when a site has no privacy page at all, which the rubric does not say.
- **Next.** Step 5: comparing two captures of the same site, and the gate sheet. The decisions above come first.

### 2027-01-02, 11:00 — Capture of real websites, step 5 and the rules for attempts and the gate

- **Step 5 (1 January, evening).** The program compares two captures of the same site, and builds the gate sheet: the researcher's own visit in an ordinary browser, saved as network export, cookie names and the text of the privacy page, set beside the capture. He fills in what he saw before the result is shown. The decisions of step 4 were built first: the neutral sentence for visits that were not made, the note for a site without a privacy page, and no "no way to reject" until the screen behind the banner's settings has been seen.
- **Step 6, part A (1 January, night; committed 2 January).** The rules below are built. A gate report counts attempts per site, missing sites by reason, failures on our side, redone sheets, and the verdict with and without explained differences.
- **How it was checked.** All 1,145 offline tests pass, with and without windows. The engineer broke the code on purpose in 172 ways, and the tests noticed every fault. His own tests also found four faults in his new code, all repaired. The capture of the synthetic sites is unchanged. The test runs with windows ran short of memory on the researcher's computer and were split into two sections.
- **Attempts (researcher, after a fresh reader).** The plan says that an incomplete capture counts as a failed attempt. The engineer had proposed leaving this to the researcher's judgement. That would have let the researcher decide, after seeing a result, which sites get another try, a quiet way of choosing the sample. Decision: an attempt is a day on which the program contacted the site; every such day counts automatically. Only failures on our side that the program detects itself (Chrome crashed, the program failed, the computer slept, the browser could not be closed) do not count; they are logged and reported. At most five days of contact per site. No capture starts before the look sheet is fully answered. The same rule applies at the gate, where a site that runs out of days because of our failures still counts as a failed gate site.
- **One look per attempt day (researcher).** The first rule, at most two looks per site, would have dropped sites whose banner alternates between two versions, and their replacement would have skewed the sample. Now a changed banner is one failed attempt, and the next day starts with a fresh look. A second look on the same day is allowed only to see what a banner's settings control opens. Practice sites are free of the three-attempt rule, but keep the limit of five days.
- **Differences between two captures (researcher, after a fresh reader).** The plan asks that nothing that could change a finding differs. So some differences can never be excused by an explanation: an outside company's domain in only one capture, because rule R3 makes any outside company that is not covered by the notice a finding; a listed tracker that differs before the choice or after Reject (R4, R5); any change in the banner's controls (R6); and a changed passage of the privacy text that touches a required element or names a company or denies using one (R1, R3). The engineer had thought that fonts and maps change no finding; under R3 they can. The site's own variation excuses a difference only when the researcher's own visit lacks an item that a capture has, because a capture can miss an item but cannot invent one. The program sorts the differences, not the researcher.
- **Reasons for a missing site** are a fixed list: no website of its own, an ordinary browser cannot open it, robots.txt forbids it, attempts used up, banner alternates. The first page of the gate sheet cannot be redone once the result has been opened. The researcher's own visit uses a fresh Chrome profile.
- **The longer reference list: the ranking (researcher, after a fresh reader).** The list is filled from one public ranking. The engineer proposed WhoTracks.me; the fresh reader checked both candidates and found third-party-web better suited: an MIT licence, a version of September 2026, and a count of how many websites use each service, from a crawl without sign-in and without a blocker, as in our capture. WhoTracks.me is the reserve; its licence is stated differently in two places, and its numbers come from users of a privacy tool. Global data, named as a limitation. The cut-off is fixed before anything is downloaded, and so is the rule for which sentence of a company's page is quoted, so that nobody can pick a mild one. Nothing is downloaded without a separate yes from the researcher.
- **For the next plan version.** Two reference lists instead of one; the attempt rules and the five-day limit; one look per day; the differences that can never be explained; the one-way rule for the site's own variation; that the list is general, not Canadian.
- **Next.** Step 6: the download program and the quote checker on local pages, then the list of pages of the ranking, for the researcher's yes.
