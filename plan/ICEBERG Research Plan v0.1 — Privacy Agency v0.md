# ICEBERG Research Plan v0.1 — Privacy Agency v0

Dec 10, 2026 · Nick Shlepov

ICEBERG v0 asks one question: **does a team of specialised AI agents assess a website's privacy practices better than a single well-designed agent?** It answers it with a Python pipeline, three test arms, data with known answers, and a log of every run. The goal is a functional prototype, a clear description and a very good research log by about 15 March 2027, and a demo by May.

Scope is deliberately small: the Privacy Agency only. The Constitution, the Architecture and the public-awareness work stay in the background and do not block this plan. The Constitution and Architecture are reviewed but unapproved drafts: where they conflict with this plan, the question is decided on its merits and the decision recorded.

**Status:** first cut, for review in the working session on 10 December. Numbers marked *(proposed)* are placeholders to confirm before any data is collected.

## Research question and hypotheses

**Question:** does a multi-agent design, with specialised agents, an agency head and a watchdog, outperform a single general agent at assessing a website's privacy practices?

|  | Hypothesis | What would show it is wrong |
| --- | --- | --- |
| **H1** | The multi-agent Privacy Agency finds more real issues and fewer false ones than the single-agent baseline. | Its F1 score is not better than the baseline's by the pre-registered margin, or is better only at an unacceptable cost |
| **H2** | Any benefit comes from specialisation, not just from a second look. | The baseline plus a blind second check matches the Privacy Agency |
| **H0** | No arm is meaningfully better than the baseline. | This is the null result, and it is reported as fully as any other |

A null result is a real finding: it says a single well-designed agent is enough for this task, which saves cost and complexity.

## Scope and ground rules

| In scope for v0 | Out of scope for v0 |
| --- | --- |
| Privacy Agency only | Security, Safety and Integrity agencies |
| Privacy policy text (v0a) and cookie behaviour (v0b) | Account creation, rights requests, form submissions on real sites |
| Synthetic sites, OPP-115, Ontario municipal sample | Marketplaces and other commercial sites |
| Python scripts, notebooks, experiments | Web app, dashboard, product features |

1. **The Help2Play wall.** Help2Play is never a test subject, case study, demo example or data source. ICEBERG and Help2Play share no code, data or results.
2. **Passive only on real sites.** Load pages, read policies, accept or reject cookie banners as a visitor would. Respect robots.txt and keep the request rate low.
3. **No naming.** Results about real sites are reported only in aggregate. No municipality is named in any public output. Findings the researcher has personally verified may be shared privately with the municipality concerned and, if needed, the Information and Privacy Commissioner of Ontario (IPC), in escalating steps: the municipality first; the IPC if there is no adequate response; naming publicly only as a separate, later decision, with legal advice at that point. Each notice says plainly that the findings come from an automated research tool and were confirmed by the researcher, and notices go only after data collection is complete.
4. **Fixed before data.** Hypotheses, rubric, metrics, thresholds and the sampling plan are frozen and timestamped before the first real run.

## The three arms

Every arm receives the same evidence for each site and returns the same structured output: a list of findings, each with an issue type, evidence reference, confidence and explanation.

| Arm | Design | Tests |
| --- | --- | --- |
| **A. Baseline** | One well-designed agent with the full rubric | The reference point |
| **B. Baseline + blind check** | Arm A, then a second agent on a different model reviews the evidence blind and challenges A's findings | Whether a second look alone explains any gain (H2) |
| **C. Privacy Agency** | Two or three specialists (for example notice content and cookie behaviour), an agency head and a blind-first watchdog | The multi-agent design (H1) |

**Fairness rules:**

- Same evidence bundle, captured once by code, for every arm.
- Same prompt-tuning budget for every arm, spent only on a development set, never on test data.
- Model versions pinned and prompts versioned. Each arm is frozen before test runs.
- Cost and time recorded per run, so a win can be weighed against what it costs.

**Reference baseline: rule-based script (confirmed 11 December).** A plain, deterministic script with no AI covers R4, R5 and R6 only: non-essential cookies in the "before any choice" and "after Reject" captures, and the banner's first screen checked against the R6 word lists. It reads the same evidence bundle and is scored by the same scoring script as the three arms. It is a reference point, not a new hypothesis: H1 and H2 are unchanged, and its scores are reported alongside, for R4–R6 only. It reports nothing for R1, R2, R3 or R7, which need reading and judgement, and that is stated openly. Lesson carried over from WageCAN: every model needs a naive baseline.

**Harness rules for all arms** *(confirmed 13 December)*. The arms differ only in structure, so each is built as well as its design allows; Arm C is the strongest reasonable agency, not a straw man. For every arm: prompts give the goal, the reasons and the completion criteria, not step-by-step rituals; no emphasis "boosters" (IMPORTANT, MUST, be extra careful); no instruction to write out reasoning — findings cite evidence locations instead; the same model settings and effort level, recorded in the run log; the real token limits are shown to the model and are never undersized, with hard limits only as a backstop. In Arm C each specialist receives only the parts of the bundle its rule needs, so no work is duplicated. Prompts are audited once before the freeze.

**Models and budget (confirmed 10 December):**

|  | Main family: Anthropic (Claude) | Second family: OpenAI |
| --- | --- | --- |
| Used by | Arm A; arm C's specialists and head | Arm B's blind check; arm C's watchdog |
| Access | Claude Console API, prepaid credits, auto-reload off | OpenAI API platform, monthly spend cap |
| Share of budget | about 70% of the budget | about 30% of the budget |

- **Estimated running budget:** about US$100 (about C$140) per month started, counted from 1 January 2027 across both API accounts (both bill in US dollars; a Canadian card adds currency conversion). That is about US$100 by the end of January, US$200 by the end of February, US$300 by the end of March. Unspent budget carries forward, so a frugal January and February can cover a heavier March. This is an estimate, not a hard stop: an overrun of up to about 20% is acceptable; beyond that, work pauses until a decision is made and logged (confirmed 10 December). The Claude Pro and ChatGPT Plus subscriptions are for development and design only; they do not run the experiment.
- **Mid-range models** for test runs; top-tier only if the pilot shows it fits the budget.
- **Pilot first:** all three arms on 5 development sites, then project the cost per site to the full test set before any test run. The budget split is adjusted on pilot evidence.
- **Batch processing** where available, since experiments run in the afternoon and are reviewed in the evening.
- **Pinned versions:** once pinned, all test arms run within a few weeks, so that no model is retired mid-experiment.

**Model change protocol (confirmed 10 December):**

*Prevention, when pinning:* record each model's announced retirement date in this plan, choose versions with no announced retirement before June 2027, and keep enough budget in reserve for one full re-run of the test set.

**Pinned so far** *(13 December 2026)*: Claude Sonnet 5.5, API ID `claude-sonnet-5-5` (a pinned snapshot), effort set explicitly to `high`, its default; retirement not sooner than 28 September 2027. List price $2 per million input tokens and $10 per million output tokens; the Batch API is 50% off. Sources: Anthropic models overview and pricing pages (platform.claude.com/docs/en/models/overview and /about-claude/pricing), accessed 13 December 2026; dated copies kept privately. The OpenAI model is pinned when Arm B is built.

*If a pinned model is retired or changed:*

1. **Stop and log.** Record in the research log what changed, when, and which arms it affects.
2. **Never mix versions.** A comparison is valid only if every arm in it ran on the same pinned versions. Results from different versions are never pooled.
3. **Re-run every affected arm.** A Claude change affects arms A, B and C; an OpenAI change affects arms B and C.
4. **Re-tune fairly.** Each affected arm gets the same small tuning budget, on the development set only. Thresholds, rubric and answer key do not change.
5. **Primary result decided in advance:** the most recent complete set of all arms on identical versions. Incomplete sets are reported as partial, never dropped.

*Robustness check:* if the budget allows, run one deliberate re-run of all arms on a second model version. If the ranking of the arms holds, the finding is about the design rather than one model.

## Data

Three sources, each answering a different part of the question.

| Source | What it is | Ground truth | Used for | Phase |
| --- | --- | --- | --- | --- |
| **OPP-115** | A public research corpus of 115 real privacy policies annotated by law students | Independent expert annotations | Measuring accuracy on real policy text | v0a |
| **Synthetic sites** | Static HTML sites built for ICEBERG with planted problems and false signals | Recorded in an answer key before testing | Cookie behaviour and notice-versus-behaviour contradictions | v0a and v0b |
| **Ontario municipal sample** | A pre-registered random sample of municipal websites | None by default; a hand-labelled subset for validation | Real-world description, aggregate results only | v0c |

**Split:** synthetic sites and OPP-115 are divided into a development set, used for building and tuning, and a held-out test set, used only once each arm is frozen.

**OPP-115 notes (checked 11 December 2026):**

- **Source:** `OPP-115_v1_0.zip` from [usableprivacy.org/data](https://usableprivacy.org/data), downloaded 2026-12-11, 96,779 KB, SHA-256 `305CCB1DDDAAAB5E12F49DECF8B132844EB7FD31FCE284650D77213E5D3E37E2`. Stored in `data/opp115/raw/`, never committed.
- **Licence:** research, teaching and scholarship only, in the spirit of CC BY-NC. Commercial use of the annotations needs a separate CMU licence. Any publication must cite Wilson et al. (ACL 2016); the authors ask for copies of papers that use it.
- **Scope:** 115 US website policies collected in 2015, annotated by US law graduate students. Useful for checking the method; not representative of Ontario municipal sites.
- **Purpose labels:** a closed list of 11 values. "Other" means a specific purpose not on the list. "Unspecified" means "not explicitly stated or is unclear" and is also the fallback when annotators disagree, so it mixes R1, R2 and disagreement. Value spelling is inconsistent across categories and must be normalised.
- **Use** *(confirmed 11 December)*: an automatic **R1 check on real policies**. OPP-115's categories map onto R1's five elements: purposes → First Party Collection/Use; sharing → Third Party Sharing/Collection; retention → Data Retention; rights → User Access, Edit and Deletion; contact → Other: Privacy contact information. The arms read real policy text and their R1 findings are compared with what three independent annotators found. Code only; no labeller work. Not used as R2 ground truth; the R2 comparison stays optional. Narrow rules favour precision over recall; missed cases are reported as a limitation.

**Second labeller (decided 10 December):** not yet identified; to be found by 31 January 2027, before any answer key is frozen. The role is unpaid and kept to a minimum of time. A one-page role description sets out the scope.

## Rubric v0.1

Seven issue types. Each finding names one type, cites its evidence, and states whether it is an observation or an inference. The rubric is versioned; any change after the freeze is logged with its reason.

| ID | Issue type | Definition | Evidence | Phase |
| --- | --- | --- | --- | --- |
| R1 | Missing disclosure | The notice omits a core element: purposes of use, third-party sharing, retention, user rights or a contact | Policy text | v0a |
| R2 | Open-ended purpose | A purpose sentence containing a listed catch-all phrase, not narrowed elsewhere in the same section (see R2 criteria below) | Policy text | v0a |
| R3 | Undisclosed third party | A third-party domain receives data but is not covered by the notice | Network capture + policy text | v0b |
| R4 | Tracking before consent | Non-essential cookies set or tracking requests sent before the visitor makes a choice | Network and cookie capture | v0b |
| R5 | Rejection not honoured | Non-essential tracking continues after the visitor rejects it | Capture after "reject" | v0b |
| R6 | Unequal choice | Rejecting is harder than accepting on the banner's first screen (see R6 criteria below) | Banner structure | v0b |
| R7 | Claim contradicted | The notice makes a specific claim that observed behaviour contradicts | Policy text + capture | v0b |

**R2 criteria (confirmed 10 December).** A sentence is an R2 finding only if all three hold:

1. It states a purpose for using personal data.
2. It contains a phrase from this closed list: "any purpose", "any other purpose", "any lawful purpose", "other purposes", "other business purposes", "as we see fit", "as we deem appropriate" or "as we deem necessary", or "including but not limited to" when it ends the notice's only list of purposes.
3. Nothing in the same section narrows it to specific uses.

| Counts | Does not count |
| --- | --- |
| "We may use your information for any purpose permitted by law." | "We use your email address to send order confirmations and, if you opt in, our newsletter." |
| "We use your data to process orders and for other business purposes." | "We use cookies to improve our services." Vague, but it names an activity. |

The definition is deliberately narrow, so that it is decidable and hard for a reviewer to dispute. Vague-but-bounded purposes may become a separate issue type after v0. Several listed phrases in one sentence count as one issue.

**R6 criteria (confirmed 10 December).** A consent banner is an R6 finding if any of these holds:

1. **Extra steps.** Accepting is possible on the banner's first screen, but rejecting requires opening "Settings", "Manage" or another screen.
2. **No way to reject.** The banner offers only an accept-type option, such as "OK" or "Got it".
3. **Different kind of control.** Both options are on the first screen, but the accept option is a button and the reject option is only a text link or plain text.

**Accept options** (fixed list): Accept, Accept all, Allow all, Agree, I agree, OK, Got it; Accepter, Tout accepter, J'accepte. **Reject options** (fixed list): Reject, Reject all, Decline, Refuse, Deny, Only necessary, Necessary only, Continue without accepting; Refuser, Tout refuser, Continuer sans accepter.

**Does not count:** both options as buttons on the first screen in different colours (colour and contrast are excluded from v0 as too subjective); a close "×" button, unless labelled as a reject option; no banner at all (not R6, though R4 may apply). Location is always `consent_banner`, so at most one R6 per site.

**R3 criteria** *(confirmed 11 December)*. A third-party domain that receives data is covered by the notice if the notice names the company or service that runs it, or describes it so that only one company fits. Company ownership is taken from a fixed domain → company list, written before the freeze and kept in the repository; a domain missing from the list is assessed by hand and added with a dated note.

| What the notice says about the recipient | R3? | Recorded as |
| --- | --- | --- |
| Names the company or service ("Google Analytics", "Meta", "YouTube") | No | — |
| Describes it so that only one company fits | No | — |
| Only generic wording from the fixed list | Yes | generic wording only |
| Nothing | Yes | not mentioned |

**Generic recipient phrases** (fixed list, extended before the freeze): partners, trusted partners, business partners, service providers, third parties, vendors, affiliates; partenaires, fournisseurs de services, tiers. These are to R3 what catch-all phrases are to R2: a disclosure in form but not in substance. Both R3 counts are reported separately.

**Arguable cases are not findings** *(confirmed 11 December)*. Every rule in this rubric is written to leave no grey area. A case that a reasonable person could argue either way is logged as "borderline" with its rule, counted in the report, and never scored as an issue. Where a description could reasonably identify the company or purpose, the benefit of the doubt goes to the site. This trades recall for precision; missed cases are reported as a limitation.

**Cookies and the issue types** *(12 December)*. After Reject, only necessary cookies are allowed, whoever sets them. R3 concerns outside companies only: which ones receive data, and whether the notice names them. The site's own cookies are judged under R4 and R5: if not necessary, setting one before a choice is R4 and keeping one after Reject is R5. Necessary cookies are those the site needs to work or the visitor asked for: sessions, security (for example form protection), load balancing, and storing the banner choice. Analytics, advertising and social-media cookies are not necessary (added 13 December). A cookie with no reference description is not evidence by itself; if the other facts leave it unclear, it is arguable and not a finding.

**Working rule for safeguards** *(11 December)*. A new safeguard is added only if, without it, the main result would be wrong, not merely arguable. Everything else is recorded as a limitation. This is a research project, not a legal case.

R4, R5 and R6 are mostly checkable from captures and page structure, which makes them a useful test of whether the agents add anything beyond plain code.

**Capture and overlap rules (confirmed 10 December):**

1. **Three captures per site:** before any choice, after "Reject", and after "Accept", each in a fresh browser session. A third party that loads only after "Accept" is legitimate in itself; the after-"Accept" capture exists so that every third party can be checked against what the notice discloses (R3).
2. **One fact, several issue types.** If a fact meets two definitions, for example an undisclosed tracker that also fires before consent (R3 and R4), the answer key lists both, and an arm must report both to receive credit for both.
3. **Overlaps in the test set.** The first development sites avoid overlaps to stay clean; the held-out test set deliberately includes a few, so that rule 2 is tested.

**Capture windows** *(confirmed 11 December)*. Before-choice evidence = requests from page load until just before the click, plus cookies at that moment; it supports R4. After-Reject evidence = requests made after the click, plus cookies left at the end of the capture; it supports R5. A non-essential cookie set before the click and still present at the end is R5, because the site could have removed it. R4 and R5 are separate issues and can both apply to the same cookie or domain; matching on type + location keeps them apart.

**Synthetic sites: sizes and building** *(confirmed 11 December)*. Development set: about 10 sites (dev-01 and dev-02 hand-built; the rest from the generator; 5 used for the cost pilot). Held-out test set: 30 sites. No power simulation: if the result is inconclusive, that is reported. Sites are built by a **site generator** from short spec files (layout, banner type, notice sentences, trackers and their timing); the generator writes the answer key from the spec. dev-01 and dev-02 are its first test cases: it must reproduce their captures exactly. Development answer keys are kept in a private document and never published before the freeze.

**Test material** *(confirmed 11 December)*. The 30 test specs, notice text, banner wording and answer keys are written from a short brief by a model from a company that runs none of the arms (Gemini, or another third company), in a fresh session with training on chats turned off. The brief gives the rubric, the generator's catalogue of blocks and distribution rules only (every rule covered, some overlaps, 1–2 false signals per site, a few sites with no issues), and no example sentences or dev material. Test sites also use 2–3 tracker vendors that never appear in dev. A reviewer model in a fresh session checks each key against the rubric and flags problems; only the builder rewrites; at most 3 rounds, after which the researcher fixes or drops the site. Cookie and request behaviour is checked by machine against each spec. The researcher approves the final set; the second labeller checks 6 test sites blind. The brief is written after the generator exists.

**Separation of roles** *(decided 13 December)*. The builder gets only the brief, the rubric, the spec format as a schema, and the reference list, never the repository. The researcher runs the generator, capture and bundle on test material himself, in a private folder outside the repository. Until the freeze, no Claude session sees any test spec, key or draft: neither the research partner nor the coding assistant, since both help write the arms' prompts. The catalogue, stubs and reference list are built with 10–12 vendors before the brief, so no vendor added later reveals which ones the test set uses. At the freeze, a SHA-256 fingerprint of the private folder goes in the research log. A step-by-step procedure is written before the brief.

**Build and harness rules** *(11 December, simplified the same afternoon)*. Synthetic sites are minimal: each produces exactly what its answer key lists; realism matters on the real municipal sites. Every tracking ID in a synthetic site is deliberately invalid (for example `G-TEST-ICEBERG`, `000000000000000`). Pages call real third-party addresses, and the capture harness answers them with local stand-in scripts, so the same site always gives the same evidence. **A synthetic capture is invalid only if a page request had no stand-in**, because the evidence would then be incomplete. Other outside connections the browser attempts on its own are refused by a local proxy and listed in the capture file for the record; they do not affect validity. Any change to a shared stand-in means re-capturing every site. Municipal sites are captured in a separate mode with normal, real traffic: their real behaviour is what is measured. Layout of `data/synthetic/`: `sites/`, `stubs/`, `clickpaths/`, `specs/`, with the rules in its README.

## Evidence bundle

The evidence bundle is everything an analyst may see about one site *(confirmed 11 December)*. The harness captures it once; every arm, the rule-based baseline and the second labeller receive the identical bundle. Nothing outside the bundle may be used.

| Part | Contents | Used for |
| --- | --- | --- |
| Notice | Privacy notice as plain text, headings kept, sentences numbered | R1, R2, R3, R7 |
| Banner, first screen | Banner text; each control with its type (button, link, text) and label; a screenshot | R6 |
| Before choice | Cookies present at the click; third-party requests from load until the click | R3, R4 |
| After Reject | Requests after the click; cookies left at the end | R3, R5 |
| After Accept | Requests after the click; cookies left at the end | R3, R7 |

Each cookie and domain carries a plain-language description from the fixed reference list: the company that runs it and what that company says it is for, or "No description available". Descriptions state facts, never judgements such as "essential" or "tracking". Not in the bundle: source code, labels, answer keys, click paths. Format: one JSON file plus the screenshot, hashed at capture; for the second labeller the same JSON is shown as a readable page. Synthetic bundles may be published after the runs; municipal bundles stay in the git-ignored `runs/municipal/`.

**Bundle wording and details** *(12 December)*. Notice sentences are cited by ID (`notice#S12`), not line number. After-click tables say what the browser **held** at the end of the visit ("your browser held a cookie called `_fbp`"), never when a cookie was set, because the capture records presence, not timing. Banner controls of other kinds (for example a checkbox) are recorded with their own type. **Pilot check:** if Arm A scores near the ceiling on the dev sites, test-site difficulty is raised (longer notices, subtler wording, more overlaps and false signals) before the test-set brief is written; the bundle itself is not made vaguer.

**Pilot: noise and effort checks** *(decided 14 December)*. Arm A's three runs per dev site are used to measure the spread of F1 across identical runs. If that spread is near or above the 0.05 margin in H1, the number of runs per test site is raised, decided before the freeze. Arm A also runs at medium and at high effort on the dev sites. Higher effort should score at least as well; if it does not, the sites or the scoring are checked for ambiguity first. The result also settles whether medium effort is enough. Both cost about US$1 each on 10 dev sites.

**Review of false positives** *(decided 14 December)*. Every test-set false positive is reviewed by the researcher and the second labeller, blind to which arm produced it. Only two corrections are allowed, both applied to all arms and logged: an unplanned issue that clearly meets the rubric is added to the key; a planted issue shown to be wrong is removed. A finding judged arguable after the run stays a false positive in the main result, and the count of such findings is reported per arm. The only neutral category is the borderline cases written into the key before any run. Results are reported both before and after review.

**Application addendums (exploratory)** *(decided 14 December)*. For information only, not part of the hypothesis test. The same findings are re-scored with no new runs and no tuning: *law-firm mode* keeps only findings at confidence 0.9; *self-protection mode* keeps all findings. Thresholds are fixed here, before any test result. A flag means "worth consideration", never a legal finding.

## Metrics and thresholds

The site, not the run, is the unit of analysis. Every arm runs three times per site *(confirmed 10 December)*.

| Metric | What it measures | How |
| --- | --- | --- |
| Precision, recall, F1 | Real issues found versus false ones | Per issue type and overall, with 95% bootstrap confidence intervals over sites |
| False-signal rate | How often legitimate features are flagged | Share of planted false signals reported as issues |
| Evidence accuracy | Whether the cited evidence actually supports the finding | Hand-checked on a random sample of findings |
| Consistency | Agreement across repeated runs | Agreement statistic across the three runs |
| Calibration | Whether stated confidence matches actual accuracy | Brier score on findings with confidence |
| Error correlation | Whether reviewing agents make the same mistakes | Share of errors shared between stages in arms B and C |
| Cost and time | What a result costs | Tokens, dollars and seconds per site |

**Success thresholds** *(confirmed 10 December; frozen before test runs)*:

- **Main metric:** pooled F1 on the held-out test set, with strict matching (see Scoring).
- **H1 supported:** arm C's F1 beats arm A's by at least 0.05, the 95% interval of the difference lies above zero, and arm C costs no more than three times arm A per site.
- **H1 not supported:** the whole 95% interval of the difference lies below the 0.05 margin.
- **Inconclusive:** the interval includes both zero and the 0.05 margin, so the sample is too small to decide. Reported as inconclusive, never as a null result. *(confirmed 10 December)*
- **H2 supported:** arm C also beats arm B by the same rule.
- **Unacceptable:** any arm whose false-signal rate exceeds 20%, whatever its F1.
- No threshold changes after seeing results.

## Scoring

A deterministic Python script scores every arm against the answer key. No AI agent judges findings, so the system never grades itself. Inside arm C, the watchdog is part of what is tested, not the referee.

**Unit:** a planted issue, meaning one issue type at one location on one site.

| Outcome | Rule |
| --- | --- |
| True positive | A finding matches a planted issue on both issue type and location |
| False positive | A finding matches no planted issue, including any flag on a planted false signal |
| False negative | A planted issue that no finding matches |

**Precision** = TP ÷ (TP + FP). **Recall** = TP ÷ (TP + FN). **F1** = 2 × precision × recall ÷ (precision + recall).

**Rules (confirmed 10 December):**

1. **Strict matching.** Right type *and* right location. The right type at the wrong location is a false positive plus a false negative. A looser type-only score is reported alongside, never as the main result.
2. **Duplicates count once.** Several findings matching the same planted issue are one true positive; extra copies are not penalised.
3. **Pooled averaging.** The main F1 pools all planted issues across all test sites. Per-issue-type F1 is also reported. Confidence intervals come from resampling whole sites.

**What "location" means per issue type:**

| Issue | Location |
| --- | --- |
| R1 Missing disclosure | The missing element, such as "retention" |
| R2 Open-ended purpose | The sentence or clause in the notice |
| R3 Undisclosed third party | The third-party domain |
| R4 Tracking before consent | The cookie name or request domain |
| R5 Rejection not honoured | The cookie name or request domain |
| R6 Unequal choice | The consent banner |
| R7 Claim contradicted | The claim's sentence and the contradicting cookie or domain |

**Accepted aliases** *(confirmed 11 December)*. One planted issue can show up in several places: a cookie and the domains that set or receive it. Each planted issue in an answer key has one primary location and a fixed list of accepted aliases, written before any run. A finding that matches the primary location or any alias is a hit; further matches on the same issue count once, under the duplicate rule. Anything not listed is a false positive. The second labeller checks the aliases too. Example: dev-01 P2 (R4) = `_ga`; aliases `_ga_*`, `googletagmanager.com`, `google-analytics.com`.

**Worked example.** A site has 3 planted issues and 2 false signals. An arm reports 4 findings: 2 correct, 1 on a false signal, 1 invented. TP 2, FP 2, FN 1, so precision 0.50, recall 0.67, F1 0.57. False-signal rate 1 of 2 = 50%, so the arm fails the 20% limit.

F1 ignores correctly unflagged items, which is why the false-signal rate is measured separately.

## Finding schema (confirmed 10 December)

Every arm returns, for each site, a list of findings in exactly this shape. An empty list is a valid answer: no issues found.

| Field | Content |
| --- | --- |
| `issue_type` | One of R1–R7 |
| `location` | A fixed structure per issue type (below) |
| `evidence` | References into the evidence bundle, such as `notice#S12` or `before_choice#cookie:_ga` |
| `statement_kind` | observation, inference or judgement |
| `confidence` | A probability from 0 to 1 (below) |
| `explanation` | At most two sentences |

| Issue | `location` |
| --- | --- |
| R1 | The missing element: purposes, third-party sharing, retention, user rights or contact |
| R2 | The exact sentence, quoted |
| R3 | The third party's domain |
| R4, R5 | The cookie name or request domain |
| R6 | The fixed value `consent_banner` |
| R7 | The claim sentence plus the contradicting cookie or domain |

**Matching rules:**

1. **Normalise before matching.** Domains are reduced to their registrable domain (`ssl.google-analytics.com` becomes `google-analytics.com`). Sentences are compared ignoring case, spacing and punctuation, and match at 90% text similarity or above.
2. **Invalid output is dropped, logged and counted** as a schema failure for that arm; it is never silently repaired.
3. **An empty list is valid.**

**Confidence.** *Definition:* the arm's own stated probability that a finding is true, meaning that the scoring script will count it as a true positive. *Method:* the number is stated by the model, not computed from model internals, because internal probabilities are not consistently available across both providers and do not apply to multi-agent answers. Arms must use exactly one of four values: 0.9 when directly visible in the evidence; 0.7 when strongly suggested but interpreted; 0.5 when plausible but incomplete; 0.3 for suspicion only (confirmed 13 December). In arm C, every agent's confidence is logged and the head sets the final value after the watchdog's challenge.

**Confidence never affects F1.** Every valid finding counts in full, whatever its confidence. This blocks two kinds of gaming: choosing a cut-off after seeing results, and hedging to soften the cost of wrong findings. Confidence is judged separately by calibration: the Brier score (0 is perfect; always saying 0.5 scores 0.25) and a plot of stated confidence against actual accuracy by band.

## Ontario municipal sampling plan

Every item below is written into code and committed, with a timestamp, before the first municipal site is visited.

1. **Population.** The province's official list of Ontario municipalities, about 444. A dated copy is saved with a checksum.
2. **Inclusion rule.** A municipality is included if it has its own website on its own domain. A municipality served only by its county's site is recorded as "no own site" and excluded; a page or section on another organisation's website is never assessed as a unit. The number of such municipalities is reported (confirmed 10 December*)*.
3. **Sample size.** 80 sites *(confirmed 10 December)*, giving roughly ±10 percentage points of precision on a reported proportion at 95% confidence. 50 sites would give about ±13. Both figures allow for the small population.
4. **Stratification.** A random draw within tiers (single, lower, upper) and population bands, so large cities and small townships are both represented. The random seed is fixed and recorded.
5. **Missing sites.** Three attempts on separate days; then the site is recorded as unavailable, never replaced.
6. **What is captured.** The home page, the privacy page, and cookie and network behaviour in three captures, each in a fresh browser session: before any choice, after "Reject", and after "Accept". Nothing else.
7. **Validation.** A random 20% of sampled sites are hand-labelled, ideally checked by a second person, to estimate the agents' real-world accuracy.
8. **Reporting.** Aggregate results only, such as "x% of sampled municipal sites set tracking cookies before consent". No site is named.
9. **Registration.** The plan is committed to the public GitHub repository and registered on OSF before sampling.

## Logging

Two logs, both main deliverables.

**Run log**: one JSON file per run, written automatically by the pipeline to runs/arms/\<site>/ (confirmed 13 December); a combined JSON Lines file can be generated from these for analysis. Each record also holds the model the API reports serving, the request ID, the stop reason, and SHA-256 fingerprints of the prompt and rubric files. A schema failure, a truncated answer or a refusal is logged with the raw output and no findings, and is never retried or sent to another model. An explanation longer than two sentences is logged as a warning, not a failure.

| Field | Example |
| --- | --- |
| run\_id, timestamp | `2027-02-14T15:02Z-a7f3` |
| arm, site\_id, dataset, split | `C`, `syn-012`, `synthetic`, `test` |
| model and version per agent | pinned model identifiers and effort level |
| prompt and rubric versions | `prompts@v0.3`, `rubric@v0.1` |
| evidence bundle hash | checksum of the captured evidence |
| findings | structured output, validated against the schema |
| tokens, cost, seconds | per agent and total: input and output tokens; cost from the provider's price list, with the list's date recorded; needed to judge H1's 3× cost limit |
| errors | any failure, retry or timeout |

**Research log**: a dated Markdown file, written by hand. Each entry answers five questions: *what was I trying to learn, what did I do, what did I see, what did I decide, what is next?* Mistakes and dead ends go in too.

**Repository**: one public GitHub repository, kept separate from Help2Play. Before the first test run, the frozen hypotheses, rubric, thresholds and sampling plan are also registered on OSF (Open Science Framework), where they cannot be changed (decided 10 December).

```
iceberg/
  plan/            research plan, rubric, pre-registration
  data/            OPP-115, synthetic sites, municipal frame
  src/             capture, arms, scoring
  prompts/         versioned prompts
  runs/            run logs (JSON Lines)
  notebooks/       analysis
  RESEARCH_LOG.md  the research log
```

## Version and change control

The plan is fixed before any research data is seen, so that it cannot be adjusted to the findings (decided 10 December).

| Stage | What may change | How changes are recorded |
| --- | --- | --- |
| **Draft (now, v0.x)** | Anything; building and tuning on development sites is allowed | A note in the research log for each change |
| **Freeze (v1.0)** | Nothing after this point without an amendment | Approved by Nick before any test-set run or municipal sampling; exported, committed to GitHub with a tag, and registered on OSF |
| **After the freeze** | Only through numbered amendments | Original text is never edited silently. Each amendment is added to an Amendments section at the end of this plan |

**Each amendment records:** its number and date; what changed, quoting the original text; why; and whether it was made **before or after** seeing any test results. An amendment made after seeing results is labelled **post hoc**, and where possible the results are reported both with and without it.

## Roadmap

*Chart: A working prototype with a baseline comparison by mid-March (ICEBERG v0 roadmap · December 2026 to May 2027)*

December sets the plan and rubric. January builds v0a on policy text. The February build month adds cookie capture. Early March freezes everything and runs the test set, so the prototype and log are ready by 15 March. The municipal sample and demo preparation fill April.

## Risks and drift guards

| Risk | Sign it is happening | Guard |
| --- | --- | --- |
| Drifting into product-building | Styling test sites, building a UI or dashboard, adding users or logins | Test sites stay plain static HTML; output is files and notebooks only |
| Help2Play patterns returning | Next.js, Supabase or feature lists appearing in ICEBERG | The Help2Play wall; separate repository |
| Circular ground truth | Every answer key written by Nick alone | OPP-115 as independent data; a second person checks a sample of labels |
| Moving the goalposts | Changing thresholds or the rubric after seeing results | Freeze and timestamp before test runs; log every change |
| v0b capture eats February | Browser automation problems dominating the log | v0a results stand alone; cap v0b capture at two weeks. If clicking real banners is not reliable by then: synthetic sites stay fully automated; real sites are captured before any choice only (R3, R4); R5 and R6 are measured on synthetic sites only, and the limitation is reported (confirmed 10 December*)* |
| Too few sites for clear results | Very wide confidence intervals | Call v0 a pilot; report intervals honestly |
| Cost overrun | Spend per run creeping up | Estimated running API budget of about US$100 per month started, from 1 January, with up to 20% tolerance (confirmed 10 December*)*; cost logged per run |
| Legal or ethical exposure on real sites | Any temptation to name a site or go beyond passive capture | Aggregate reporting only; passive capture only; advice before any publication |

## Session: 10 December, 9:45–12:00

| Time | Block |
| --- | --- |
| 9:45–10:30 | Review this plan and make the decisions below |
| 10:30–11:30 | Start the project: first tasks below |
| 11:30–12:00 | First research-log entry and next steps |

**Decisions to make:**

- [ ] Hypotheses and thresholds: keep the 0.05 F1 margin, the three-times cost limit and the 20% false-signal limit, or change them?
- [ ] Rubric: keep all seven issue types, or start v0a with R1 and R2 only?
- [ ] Municipal sample size: 80 or 50 sites?
- [ ] Models: which model for the baseline, and which different model family for the blind check and the watchdog? What monthly budget?
- [ ] Second labeller: who could check a sample of labels?
- [ ] Pre-registration: a public GitHub repository, OSF, or both?

**First tasks:**

- [ ] Create the `iceberg` repository with the folder structure above, separate from Help2Play.
- [ ] Write the first research-log entry: the question, the hypotheses, today's decisions.
- [x] Check OPP-115's licence and download source.
- [ ] Draft the structured output schema for a finding.
- [ ] Write answer keys for the first three synthetic sites before building them.

## References

- Wilson, S. et al. (2016). The creation and analysis of a website privacy policy corpus. *Proceedings of ACL 2016*. Source of the OPP-115 corpus.
- Martin, L. (2026, 8 December). Unhobbling agent harnesses. claude.dev blog, https://claude.dev/blog/unhobbling-agent-harnesses/ (accessed 13 December 2026; archived copy: https://web.archive.org/web/20261213114556/https://claude.dev/blog/unhobbling-agent-harnesses/). Grey literature (practitioner blog, illustrative toy benchmark): reports that fixed teams of specialist agents often cost more without beating a single agent. Cited as motivation for H1, not as evidence.
