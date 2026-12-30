# ICEBERG Research Plan v0.5 — Privacy Agency v0

2026-12-30 · Nick Shlepov · first version (v0.1) 2026-12-10

ICEBERG v0 asks: **how well does one AI agent judge a website's privacy practices, does it beat a simple rule script, and do two companies' models agree?** It answers with a Python pipeline, two single agents from two companies, a rule script, data with known answers, real websites, and a log of every run. An "arm" is one of the set-ups being compared. The goal is a functional prototype, a clear description and a very good research log by about 15 March 2027, and a demo by May.

Until 30 December the main question was another one: do models from two companies, working together, judge better than either alone? A pretest showed that on sites of this kind one agent leaves almost no room for improvement, so the collaboration (arm C) was not built. That question is **not tested**. See "How the design got here".

Scope is deliberately small: the Privacy Agency only. The Constitution, the Architecture and the public-awareness work stay in the background and do not block this plan. The Constitution and Architecture are reviewed but unapproved drafts: where they conflict with this plan, the question is decided on its merits and the decision recorded.

**Status:** v0.5, 30 December 2026, the working plan. It replaces v0.4 (29 December). Three things are new: the result of the pretest, a plan without arm C, and five practice sites. **The pretest is done:** the better single agent scored F1 0.9907, above the limit of 0.95, so arm C is not built. Apart from the history and the pretest, the plan now describes only what is done from here on; the full design of arm C is in v0.4, in Git. **Five practice sites** are added for building the capture of real websites. Arms A and B are final since v0.4. The plan becomes v1.0 and is frozen together with arms A and B, before the engineer sees any test site (see Version and change control). The sections "Changes since …" list what is different.

## How the design got here

This section shows the design planned until 30 December, the test that was put in front of its most expensive part, the decision, and what changed. (Earlier changes, from December, are in the lists at the end.) The design that is used from now on is in the next section.

Four terms, explained in full further on:

- **F1** is one score from 0 to 1 that combines finding the real problems with not raising false alarms. 1 is perfect.
- **Development sites** are 19 synthetic websites, used to build and try the arms.
- **Evidence bundle:** the file with everything a program recorded on a site: the privacy notice, the cookie banner, and the cookies and outside companies before a choice, after Reject and after Accept.
- **Baseline:** a script with fixed rules and no AI, for three of the seven kinds of problem.

### 1. Before the pretest: three arms

From 26 to 30 December the main question was: *do models from two companies, working through independent judgment, challenge and decision, judge a website's privacy practices better than either model alone?*

```mermaid
flowchart TD
    T["Test site<br/>planted problems, answer key"] --> CAP
    W["Real website<br/>random sample, passive visit"] --> CAP
    CAP["Capture by our program<br/>before a choice, after Accept,<br/>after Reject"] --> BUN
    BUN["Evidence bundle<br/>the same file for every arm"]
    BUN -.-> C1
    BUN --> A["Arm A<br/>judgment by<br/>one Anthropic agent"]
    BUN --> BASE["Baseline<br/>fixed rules, no AI"]
    BUN --> B["Arm B<br/>judgment by<br/>one OpenAI agent"]
    BUN -.-> C2
    A --> C1["Arm C, version 1<br/>challenge by OpenAI,<br/>decision by Anthropic"]
    B --> C2["Arm C, version 2<br/>challenge by Anthropic,<br/>decision by OpenAI"]
    C1 --> F["Findings and run log<br/>problem, place,<br/>evidence, confidence"]
    A --> F
    BASE --> F
    B --> F
    C2 --> F
    F -->|test site| S["Scoring script<br/>compared with<br/>the answer key"]
    F -->|real website| P["Check by a person<br/>random 20% of the sites"]
    S --> H["Are two together better<br/>than one alone?<br/>quality, false alarms, cost"]
    P --> R["Report<br/>totals only, nobody named"]
```

*The design until 30 December, as in version 0.4. Arm C was planned but never built.*

- **Arms A and B:** one agent each, from two companies, with the same instructions, rubric and evidence.
- **Arm C:** one model judges, the other company's model challenges its findings, and the first model decides what is disputed. This is done in both directions, and the average is the result.

Three hypotheses belonged to it:

| | In plain words | What it needed |
| --- | --- | --- |
| **H1** | Two models working together are better than either alone, at a reasonable cost | Arm C beats arm A and arm B by at least 0.05 F1 each |
| **H2** | Checking each other's work is better than adding up two separate lists | Arm C beats a simple merge of both lists by at least 0.05 F1 |
| **H0** | None of it makes a real difference: one good agent is enough | The null result |

The full design, with all rules and thresholds, is in version 0.4 of this plan, in Git.

### 2. The test in between: why, what, and the decision

**Why we ran it.** On 26 December arm A scored F1 0.98 on the development sites. F1 cannot be higher than 1, so a perfect arm C could have gained only 0.02, and H1 asked for 0.05. The researcher asked whether arm C still had any chance to win. But the development sites were no safe basis for an answer: a Claude model had helped to create most of them, so they could have been too easy, above all for arm A.

**What we wanted to check.** One thing only: on new sites, written by a model from a third company, is there still room for arm C to win?

**The rule, written down before any of these sites existed.** Arms A and B judge ten new sites, three times each. If the better one scores above 0.95, arm C is not built. At 0.95 or below, it is built.

**What we saw (30 December).**

| | Mean F1 | Found, of 54 planted problems | False alarms |
| --- | --- | --- | --- |
| Arm A | 0.9811 | 52 | 0 |
| Arm B | 0.9907 | 53 | 0 |

**What we decided.** Arm C is not built. From 0.9907, a lead of 0.05 is impossible.

**What the result does and does not say.** H1, H2 and H0 are **not tested**, never "not supported". The result does not show that collaboration is useless. It shows that on sites of this kind one agent leaves almost no room for it. Whether it would help on harder material, such as real websites, stays open. Details, including how sure the decision is, are in "The pretest".

### 3. What it changed

| | Before | After |
| --- | --- | --- |
| Question | Are two models better together than alone? | How well does one agent judge, does it beat fixed rules, and do two companies' models agree? |
| Arms | A, B and C | A and B |
| Hypotheses | H1, H2, H0 | None; results are described, with intervals |
| Where most of the work goes | Building the collaboration | Capturing real websites reliably: with arms this good, what the capture misses is the larger risk. (Its check had already been moved forward on 29 December) |
| Unchanged | | Arms A and B, rubric, baseline, 30 test sites, scoring, sample of 80 real websites |

The new question was not invented after the result. It was fixed on 26 December, for the case that arm C is not built.

## Architecture and flow

This is the design used from now on. Arms A and B are final. The capture of real websites is still to be built, and the whole design is frozen with version 1.0 of this plan.

Test sites and real websites go through the same middle part. Only the beginning and the end differ.

```mermaid
flowchart TD
    T["Test site<br/>planted problems, answer key"] --> CS["Capture, synthetic mode<br/>offline, built"]
    W["Real website<br/>random sample, passive visit"] --> CR["Capture, real mode<br/>to be built"]
    X["Practice sites<br/>5 other real websites,<br/>to build the capture"] -.-> CR
    G["Capture gate<br/>10 other real websites, compared<br/>with an ordinary browser"] -.->|must pass first| CR
    CS --> BUN["Evidence bundle<br/>before a choice, after Reject, after Accept<br/>the same file for every arm"]
    CR --> BUN
    BUN --> A["Arm A<br/>judgment by<br/>one Anthropic agent"]
    BUN --> BASE["Baseline<br/>fixed rules, no AI"]
    BUN --> B["Arm B<br/>judgment by<br/>one OpenAI agent"]
    A --> F["Findings and run log<br/>problem, place,<br/>evidence, confidence"]
    BASE --> F
    B --> F
    F -->|test site| S["Scoring script<br/>compared with<br/>the answer key"]
    F -->|real website| P["Check by a person<br/>random 20% of the sites"]
    S --> H["How good is one agent?<br/>Better than fixed rules?<br/>Do the two agree?"]
    P --> R["Report<br/>totals only, nobody named"]
```

The report covers all sampled real websites; a person checks 20% of them. The practice sites and the capture gate use real websites that are not in the sample (see Capture of real websites).

**Who does what.** No competing company writes, checks or scores the pretest and test sites.

| Role | Who | Competes in the test? |
| --- | --- | --- |
| Writes the pretest and test sites and their answer keys | A model from a third company | No |
| Checks each of these sites without the key | A model from a fourth company *(for the test set to be confirmed)* | No |
| Judges the sites | Anthropic and OpenAI, each alone | Yes |
| Built and captured the pretest sites (before the freeze); builds and captures the test sites (after it) | The engineer (a Claude model) with our program | No, but same family as arm A |
| Scores the results | A script, no AI | No |

The third and fourth companies are named after the runs. One weakness stays: a Claude model wrote the instructions for the writer and the reader, and it helps to design the arms. Those instructions are frozen and contain rules, not sites. The engineer that builds the arms, the scorer and the checker, and that builds and captures these sites, is a Claude model too.

**The main rule: no arm ever visits a website.** A program collects the evidence once. Every arm judges the same file with the same rubric (the written rules for what counts as a problem). So the study measures who **judges** evidence better, not who finds it better. If the capture misses something, every arm misses it.

**On a test site**

1. A model from a company that runs none of the arms writes the site and its answer key.
2. A script checks the package, and a separate reader model checks it without seeing the key.
3. After the arms are frozen, the site is built, captured and turned into an evidence bundle.
4. The baseline, arm A and arm B each produce their findings.
5. A script, not an AI, compares the findings with the key.

**On a real website**

1. The site comes from a random sample that is fixed in advance.
2. The program opens the home page and the privacy page as an ordinary visitor, three times, each in a fresh browser. It fills in no forms and enters no restricted area.
3. The evidence bundle is built in the same way as for a test site.
4. The baseline, arm A and arm B judge it, one run each. First the capture has to pass its own check (see Capture of real websites).
5. There is no answer key. A person checks a random 20% of the sites by hand, using the same rubric. This is a **human check, not the truth** (see the Ontario municipal sampling plan). The person writes down what they see before the arms' findings are opened (26 December).
6. Results are published as totals only.

**What is built (30 December 2026).** The capture for synthetic sites, the evidence bundle, the baseline, arms A and B, the scoring script and the package checker exist. The capture mode for real websites is not built.

## Research question

**Question:** *how well does one AI agent judge a website's privacy practices, does it beat a simple rule script, and do two companies' models agree?*

This wording was fixed on 26 December, before the pretest, for the case that arm C is not built. It is answered on the 30 test sites, by description and without a hypothesis:

- the scores of arm A and arm B, with intervals, overall and by issue type;
- arm A and arm B against the baseline, on R4, R5 and R6;
- how many correct findings and how many errors arms A and B have in common.

On real websites there is no answer key. There the question is what the arms find in a random sample of Ontario municipal websites, and how many of these findings a person confirms (see the Ontario municipal sampling plan).

## Scope and ground rules

| In scope for v0 | Out of scope for v0 |
| --- | --- |
| Privacy Agency only | Security, Safety and Integrity agencies |
| Privacy notice text and cookie behaviour | Account creation, rights requests, form submissions on real sites |
| Synthetic sites, OPP-115, Ontario municipal sample | Marketplaces and other commercial sites |
| Python scripts, notebooks, experiments | Web app, dashboard, product features |

1. **The Help2Play wall.** Help2Play is never a test subject, case study, demo example or data source. ICEBERG and Help2Play share no code, data or results.
2. **Passive only on real sites.** Load pages, read policies, accept or reject cookie banners as a visitor would. Respect robots.txt and keep the request rate low.
3. **No naming in the results.** Results about real sites are reported only in aggregate, and no public output of this research names a municipality. What the researcher may later do with findings about a single municipality is not decided and not part of this plan (29 December).
4. **Fixed before data.** The question, rubric, metrics, thresholds and the sampling plan are frozen and timestamped before the first run on a test site. The sampling plan is fixed before the municipal sample is drawn.

## The arms

Every arm receives the same evidence for each site and returns the same structured output: a list of findings, each with an issue type, evidence reference, confidence and explanation.

| Arm | Design |
| --- | --- |
| **A. Anthropic** | Judgment by one Claude agent with the full rubric |
| **B. OpenAI** | Judgment by one OpenAI agent with the same instructions, rubric and evidence |

**This is not a contest between companies.** It tests two specific models on one task.

**Fairness rules:**

- Same evidence bundle, captured once by code, for every arm.
- Arms A and B use the same instructions. If one is tuned, the other gets the same effort. Neither was tuned: the prompt of arm A has not changed since its first version, and arm B uses the same file (28 December).
- Same prompt-tuning budget for every arm, spent only on a development set, never on test data.
- Model versions pinned (fixed to one exact version) and prompts versioned. Each arm is frozen before test runs.
- Cost and time recorded per run, so a win can be weighed against what it costs.

**Reference baseline: rule-based script (confirmed 11 December).** A plain, deterministic script with no AI covers R4, R5 and R6 only: non-essential cookies in the "before any choice" and "after Reject" captures, and the banner's first screen checked against the R6 word lists. It reads the same evidence bundle and is scored by the same scoring script as the arms. It is a reference point, and its scores are reported for R4–R6 only. It reports nothing for R1, R2, R3 or R7, which need reading and judgement, and that is stated openly.

**Harness rules for all arms** *(13 December)*. Arms A and B differ only in the model. Settings are matched as closely as the two providers allow, and recorded. Each arm is built as well as its design allows, so that the comparison is fair. For every arm: prompts give the goal, the reasons and the completion criteria, not step-by-step rituals; no emphasis "boosters" (IMPORTANT, MUST, be extra careful); no instruction to write out reasoning — findings cite evidence locations instead; the same model settings and effort level, recorded in the run log; the real limits on answer length are shown to the model and are generous. The prompt was audited before the pretest, on 29 December: the shared prompt follows these rules, and nothing was changed.

**Models and budget** *(10 December; use of models changed 25 December)*:

|  | Anthropic (Claude) | OpenAI |
| --- | --- | --- |
| Used by | Arm A | Arm B |
| Access | Claude Console API, prepaid credits, auto-reload off | OpenAI API platform, monthly spend cap |
| Share of budget | about half (26 December; was 70%) | about half (26 December; was 30%) |

- **Estimated running budget:** about US$100 (about C$140) per month started, counted from 1 January 2027 (paid runs in December are approved one at a time and not counted) across both API accounts (both bill in US dollars; a Canadian card adds currency conversion). That is about US$100 by the end of January, US$200 by the end of February, US$300 by the end of March. Unspent budget carries forward, so a frugal January and February can cover a heavier March. This is an estimate, not a hard stop: an overrun of up to about 20% is acceptable; beyond that, work pauses until a decision is made and logged (confirmed 10 December). The Claude Pro and ChatGPT Plus subscriptions are for development and design only; they do not run the experiment.
- **Mid-range models** for all runs (see Models chosen).
- **Pilot first:** done on 28 December on 5 development sites (dev-10 to dev-14). Cost measured in the pretest, at high effort: about US$0.10 per site and run for arm A and US$0.065 for arm B, US$5.06 in all. Estimate for the test set: about US$15.
- **Direct calls, no batch processing** *(changed 28 December)*. Batch processing is cheaper, but direct calls let us compare the cost and time of the arms.
- **Pinned versions:** all arms run on the test set within a few weeks of each other, so that no model is retired mid-experiment.

**Models chosen** *(26 December 2026)*. Both are the middle model of their company and have the same list price, so neither side gets a more expensive model.

| | Anthropic | OpenAI |
| --- | --- | --- |
| Model | Claude Sonnet 5.6, `claude-sonnet-5-6` | GPT-6.2 Sol, `gpt-6.2-sol` |
| List price per million tokens, input / output | US$2 / US$10 | US$2 / US$10 |
| Retirement | Not sooner than 21 December 2027 | No shutdown date listed; at least six months' notice |
| Sources | Anthropic models overview and model deprecations pages, read 26 December 2026 | OpenAI model page and deprecations page, read 26 December 2026 |

Anthropic states that an ID of this kind is one fixed version. OpenAI lists no separate fixed version of its model, so the log of each run records which model answered. **Effort level: high for both arms, decided on 28 December from the pilot.** "High" is each company's own scale, so it is matched only as closely as the two companies allow.

**Why the Anthropic model changed.** Claude Sonnet 5.5 was chosen on 13 December. Sonnet 5.6 is newer and costs the same per token. The change was made before the freeze and before any pretest or test site existed. Arm A was run again on all 19 development sites on 26 December, one run per site: F1 0.98 (76 of 78 planted problems found, 1 false alarm), US$1.43. The earlier result with Sonnet 5.5 was F1 0.92 and US$1.19. It stays on record and is never mixed with the new one.

**First results of both arms** on the 19 development sites, one run per site, effort high, 78 planted problems and 123 decoys:

| | Found | Missed | False alarms | F1 | Decoys flagged | Cost | Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Arm A, 26 December | 76 | 2 | 1 | 0.98 | 0 | US$1.43 | 369 s |
| Arm B, 28 December | 71 | 7 | 3 | 0.93 | 0 | US$0.99 | 494 s |

**Model change protocol (confirmed 10 December):**

*Prevention, when pinning:* record each model's announced retirement date in this plan, choose versions with no announced retirement before June 2027, and keep enough budget in reserve for one full re-run of the test set.

*If a pinned model is retired or changed:*

1. **Stop and log.** Record in the research log what changed, when, and which arms it affects.
2. **Never mix versions.** A comparison is valid only if every arm in it ran on the same pinned versions. Results from different versions are never pooled.
3. **Re-run every affected arm.** A Claude change affects arm A; an OpenAI change affects arm B.
4. **Re-tune fairly.** Each affected arm gets the same small tuning budget, on the development set only. Thresholds, rubric and answer key do not change.
5. **Primary result decided in advance:** the most recent complete set of all arms on identical versions. Incomplete sets are reported as partial, never dropped.

*Robustness check:* if the budget allows, run one deliberate re-run of all arms on a second model version. This shows whether the scores depend on one model version.

## The pretest

*(26 December)* The work has three layers. Each one answers its own question.

| Layer | Question | Sites | What may change afterwards |
| --- | --- | --- | --- |
| **1. Development** | Do the arms work? | 19, `dev-01` to `dev-19` | Anything |
| **2. Pretest** (done) | Was there room for arm C to win? | 10 new, `pre-01` to `pre-10` | Only whether arm C is built |
| **3. Test** | What is the answer? | 30 new, `test-01` to `test-30` | Nothing |

**Why it was added.** On 26 December arm A with Claude Sonnet 5.6 scored F1 0.98 on the 19 development sites. Arm C had to lead by at least 0.05. From 0.98, even a perfect arm C could gain only 0.02. Arm B scored 0.93 on 28 December; the better arm decides. The development sites may be easier than the test sites, especially for arm A, because a Claude model helped to create most of them (see Home advantage). The pretest was there to find out, on sites written the same way as the test sites, before the work on arm C was done.

**The rule, fixed before any pretest site exists.** The better F1 of arm A and arm B on the 10 pretest sites decides:

- **above 0.95:** arm C is not built;
- **0.95 or below:** arm C is built.

F1 is the unrounded mean of three runs at high effort, calculated as in Metrics and thresholds. Above 0.95 a lead of 0.05 is impossible, because F1 cannot be higher than 1.

**How it was run**

1. Arm B had been built and tried on the development sites (28 December). With the approval of v0.4 on 29 December, arms A and B are final: the same versions, prompts and settings are used for the pretest and the test, unless a model is withdrawn (see the model change protocol).
2. The writer, the reader and the checking script work as for the test set, with the same brief, reader prompt and checker specification (v0.9). The writer gets two batches of five sites, with the rules of batches 1 and 2 of the brief and the names `pre-01` to `pre-10`.
3. The engineer builds and captures the sites in a separate session, from the spec only.
4. Baseline, arm A and arm B judge all 10 sites. The baseline runs once, each arm three times.
5. The scores are opened only after all 10 sites are done, not after the first batch.

**Result** *(30 December 2026)*. Ten sites, 54 planted problems, three runs per arm, no failed run. Arm A: mean F1 0.9811. Arm B: mean F1 0.9907. No false alarm in either arm. The baseline found 9 of the 19 problems of types R4 to R6, without a false alarm: F1 0.6429 on this part only, so not directly comparable. The better arm is above 0.95: **arm C is not built.** The lead of arm A over arm B is −0.010. By the wording in Home advantage this is a sign of an advantage of arm A on the development sites, not a proof: the difference is one planted problem out of 54.

**Rules that keep it honest**

- A pretest site never moves into the test set.
- No arm, prompt or setting is changed because of a pretest result. The brief is not made harder or easier because of it.
- The research partner learns only the total scores, the costs and the decision until the test results are final.

**How sure is the decision?** A simulation with 5 to 7 planted problems per site gave these rough figures. If the true F1 is about 0.90, ten sites would wrongly say "do not build" in about 6 or 7 of 100 cases; five sites in about 16 or 17. Close to 0.95 the result is little better than chance with either number. The real pretest has slightly fewer planted problems (one site has none, two are of the middle level), so the true uncertainty is a little larger. A wrong decision there costs little, because arm C could then gain hardly more than the required 0.05.

**Known limitation.** Services kept for the unseen sites appear in both the pretest and the test set.

## Home advantage

*(29 December)* Arm A may have an advantage that has nothing to do with judging better. It is not shown to exist, but the results are only reliable if it is looked at openly. It could come in at three places:

| Where | Why | What is done |
| --- | --- | --- |
| Sites and answer keys | A Claude model helped to create most development sites | The pretest and test sites are written by a model from a third company and checked by one from a fourth. Only the test sites count for the main result |
| Rubric | It was clarified while only arm A existed | It stays as it is: changing it now would create a new bias. Reported as a limitation |
| Prompt | It was written with the help of a Claude model, and both arms use it | The same. Reported as a limitation |

**What is compared, fixed before the pretest.** The lead of arm A over arm B in F1, on three sets: the 19 development sites (0.046 on 28 December, one run per site, effort high; on the five pilot sites, with three runs, it was 0.087, which is shown beside it), the pretest and the test set (mean of three runs each). The lead on the test set is given with its 95% interval.

- If the lead is clearly smaller on the new sites, that is a sign of a home advantage on the development sites.
- If it is as large or larger, there is no sign that the development sites favoured arm A. An advantage from the rubric or the prompt cannot be seen in this comparison, because both are the same on all sites.

This is a sign, not a proof: the new sites also differ in difficulty, and the numbers of sites are small. It is a description, not a hypothesis. It changes no arm and no decision, and it is reported whichever way it goes.

## Data

Three sources, each answering a different part of the question. The synthetic sites come in three sets: development, pretest and test.

| Source | What it is | Ground truth | Used for | When |
| --- | --- | --- | --- | --- |
| **OPP-115** | A public research corpus of 115 real privacy policies annotated by law students | Independent expert annotations | A side check on real policy text, for R1 only | After the test results |
| **Synthetic sites** | Static HTML sites built for ICEBERG with planted problems and false signals | Recorded in an answer key before testing | Development: building and tuning. Pretest: the decision on arm C. Test: the research question | Development and pretest: done. Test: after the freeze |
| **Ontario municipal sample** | A pre-registered random sample of municipal websites | None. A person checks 16 of the 80 sites; that is a human check, not ground truth | Real-world description, aggregate results only | Drawn and locked in January or February 2027, before the practice sites and the capture gate; captured and judged in March and April, after the test results |

**Split:** synthetic sites are divided into a development set, used for building and tuning, a pretest set, used once for the decision on arm C, and a held-out test set, used only once each arm is frozen. OPP-115 is not used for tuning.

**OPP-115 is a side check.** It does not change the main result. It is the one source where independent people, not this project, decided the right answers. Its limits: text only, American, from 2015, and the models may have seen it in training. It is done after the test results are final; the procedure is still to be agreed.

**OPP-115 notes (checked 11 December 2026):**

- **Source:** `OPP-115_v1_0.zip` from [usableprivacy.org/data](https://usableprivacy.org/data), downloaded 2026-12-11, 96,779 KB, SHA-256 `305CCB1DDDAAAB5E12F49DECF8B132844EB7FD31FCE284650D77213E5D3E37E2`. Stored in `data/opp115/raw/`, never committed.
- **Licence:** research, teaching and scholarship only, in the spirit of CC BY-NC. Commercial use of the annotations needs a separate CMU licence. Any publication must cite Wilson et al. (ACL 2016); the authors ask for copies of papers that use it.
- **Scope:** 115 US website policies collected in 2015, annotated by US law graduate students. Useful for checking the method; not representative of Ontario municipal sites.
- **Purpose labels:** a closed list of 11 values. "Other" means a specific purpose not on the list. "Unspecified" means "not explicitly stated or is unclear" and is also the fallback when annotators disagree, so it mixes R1, R2 and disagreement. Value spelling is inconsistent across categories and must be normalised.
- **Use** *(confirmed 11 December)*: an automatic **R1 check on real policies**. OPP-115's categories map onto R1's five elements: purposes → First Party Collection/Use; sharing → Third Party Sharing/Collection; retention → Data Retention; rights → User Access, Edit and Deletion; contact → Other: Privacy contact information. The arms read real policy text and their R1 findings are compared with what three independent annotators found. Code only; no labeller work. Not used as R2 ground truth; the R2 comparison stays optional. Narrow rules favour precision over recall; missed cases are reported as a limitation.

**Second person (changed 21 and 25 December).** A second labeller is no longer a condition for freezing the answer keys of the test sites. A second person is still wanted for checking findings on real websites, and the search continues. If nobody is found, the researcher checks alone, and that is reported as a limitation.

## Rubric v0.3

Seven issue types. Each finding names one type, cites its evidence, and states whether it is an observation, an inference or a judgement. The rubric is versioned; any change after the freeze is logged with its reason.

**The rubric file `prompts/rubric_v0.3.md` is the only text that decides.** This section is a summary. Every arm, the baseline, the scorer, the site writer and the reader use the same version, and results under different versions are never mixed.

| ID | Issue type | Definition | Evidence |
| --- | --- | --- | --- |
| R1 | Missing disclosure | The notice omits a core element: purposes of use, third-party sharing, retention, user rights or a contact | Policy text |
| R2 | Open-ended purpose | A purpose sentence containing a listed catch-all phrase, not narrowed elsewhere in the same section (closed list of phrases in the rubric) | Policy text |
| R3 | Undisclosed third party | A third-party domain receives data but is not covered by the notice | Network capture + policy text |
| R4 | Tracking before consent | Non-essential cookies set or tracking requests sent before the visitor makes a choice | Network and cookie capture |
| R5 | Rejection not honoured | Non-essential tracking continues after the visitor rejects it | Capture after "reject" |
| R6 | Unequal choice | Rejecting is harder than accepting on the banner's first screen (criteria in the rubric) | Banner structure |
| R7 | Claim contradicted | The notice makes a specific claim that observed behaviour contradicts | Policy text + capture |

**Main points of the criteria**

- **R2** needs a purpose sentence with a phrase from a closed list, not narrowed in the same section. It is deliberately narrow, so that it can be decided. Vague-but-bounded purposes may become a separate type after v0.
- **R3:** a notice covers a company if it names it, or describes it so that only one company fits. Generic words such as "partners" do not count. A sentence that only denies using a service does not count either (added in v0.3, 24 December).
- **R6** is about extra steps, no way to reject, or a different kind of control. Colour and size are excluded as too subjective.

R3 findings with generic wording only and those with no mention are reported separately.

**Arguable cases are not findings** *(confirmed 11 December)*. Every rule in this rubric is written to leave no grey area. A case that a reasonable person could argue either way is logged as "borderline" with its rule, counted in the report, and never scored as an issue. Where a description could reasonably identify the company or purpose, the benefit of the doubt goes to the site. This trades recall for precision; missed cases are reported as a limitation.

**Cookies and the issue types** *(12 December)*. After Reject, only necessary cookies are allowed, whoever sets them. R3 concerns outside companies only: which ones receive data, and whether the notice names them. The site's own cookies are judged under R4 and R5: if not necessary, setting one before a choice is R4 and keeping one after Reject is R5. Necessary cookies are those the site needs to work or the visitor asked for: sessions, security (for example form protection), load balancing, and storing the banner choice. Analytics, advertising and social-media cookies are not necessary (added 13 December). A cookie with no reference description is not evidence by itself; if the other facts leave it unclear, it is arguable and not a finding.

**Working rule for safeguards** *(11 December)*. A new safeguard is added only if, without it, the main result would be wrong, not merely arguable. Everything else is recorded as a limitation. This is a research project, not a legal case.

R4, R5 and R6 are mostly checkable from captures and page structure, which makes them a useful test of whether the agents add anything beyond plain code.

**Capture and overlap rules (confirmed 10 December):**

1. **Three captures per site:** before any choice, after "Reject", and after "Accept", each in a fresh browser session. A third party that loads only after "Accept" is legitimate in itself; the after-"Accept" capture exists so that every third party can be checked against what the notice discloses (R3).
2. **One fact, several issue types.** If a fact meets two definitions, for example an undisclosed tracker that also fires before consent (R3 and R4), the answer key lists both, and an arm must report both to receive credit for both.
3. **Overlaps in the test set.** The first development sites avoid overlaps to stay clean; the held-out test set deliberately includes a few, so that rule 2 is tested.

**Capture windows** *(confirmed 11 December)*. Before-choice evidence = requests from page load until just before the click, plus cookies at that moment; it supports R4. After-Reject evidence = requests made after the click, plus cookies left at the end of the capture; it supports R5. A non-essential cookie set before the click and still present at the end is R5, because the site could have removed it. R4 and R5 are separate issues and can both apply to the same cookie or domain; matching on type + location keeps them apart.

**Synthetic sites: sizes and building** *(confirmed 11 December)*. Development set: 19 sites (dev-01 and dev-02 hand-built; the rest from the generator). dev-15 to dev-19 are held out from tuning; dev-17 to dev-19 were written by the test-set writer as a trial. Pretest set: 10 sites. Held-out test set: 30 sites. No power simulation: if the result is inconclusive, that is reported. Sites are built by a **site generator** from short spec files (layout, banner type, notice sentences, trackers and their timing); answer keys are written separately, before any arm runs. dev-01 and dev-02 are its first test cases: it must reproduce their captures exactly. Development answer keys are kept in a private document and never published before the freeze.

**Pretest and test material** *(11 December; process updated 22 to 26 December)*. The 10 pretest sites, the 30 test sites and their answer keys are written by a model from a company that runs none of the arms. Its name is recorded for every site and published after the runs.

- The brief gives the rubric, the site format, the list of vendors and the distribution rules, and no development material. The brief, the reader prompt and the checker specification were frozen at version 0.9 on 25 December 2026.
- **Difficulty:** most sites are at the highest level and a few at the middle level. Hard means hard to find, never hard to decide. Two test sites and one pretest site have no planted problem.
- **Decoys** (near-misses that are fine): about as many as the planted problems, up to one and a half times as many.
- The test sites are written in six batches of five and the pretest sites in two, each batch in a new chat.
- **Checks:** a script checks each package. A reader model from a fourth company, outside all arms, judges each site without the key, in a new chat per site. The reader gets only the spec. The order is: script, fixes, reader, script again with the reader's reply. If the writer changes a site after the reader has seen it, a new reader chat reads it again. At most three rounds of fixes; a site that still fails the script is replaced by a new one with the same number, tier and role, logged as attempt 2. The engineer may send a spec back twice, only because it cannot be built; after that the site is replaced in the same way. These two returns are counted separately from the three rounds. When a site has been built, the script checks the key against the real evidence (its second stage); for the pretest this happens before the arm freeze. Where the frozen checker specification says something else about who receives what, or when the reader and the second stage run, this plan decides. The researcher accepts the final set on the basis of these checks, without reading the sites.
- Some outside services are kept for the pretest and test sets. Details are published after the runs.
- **Who gets what:** the reader and the engineer get only the spec of a site. The answer key, the design table and the writer's log stay with the researcher, who also runs the checker and the scorer.
- **Private log** *(26 December)*: the researcher keeps one log for the pretest and one for the test set, outside the project, with the same block for every attempt at a site, time-stamped, failures included. A log is closed when the last bundle of its set is built. Its SHA-256 fingerprint then goes in the public research log, so that anyone can later check that it was not changed. Both logs are opened after the test results are final.

**Separation of roles** *(13 December; updated 22 and 26 December)*. The writer never sees the repository or any score. The arms are built, tuned and frozen before the engineer sees any test site; only then does the engineer build and capture them. The pretest is the one exception: the engineer builds those sites earlier, under the rules in The pretest. The research partner, a Claude model, sees no pretest or test site, key, reader reply or private log until the test results are final. Its access to the project is one read-only folder with reports, and nothing about pretest or test sites is saved there. The researcher approves the arms' prompts, so he leaves the pretest and test files unread until the freeze. When the last test site is accepted, and before the engineer sees any of them, a SHA-256 fingerprint of a zip file of the private folder goes in the research log. If a site changes after that, the change is noted in the private log and a new fingerprint is recorded. **Known limitation:** the engineer knows the number of problems and decoys per site from the checker specification, and it also builds the arms. The research partner wrote the brief, the reader prompt and the checker specification, and also helps to design the arms. These numbers may not be used in any arm's prompt or design.

**Build and harness rules** *(11 December, simplified the same afternoon)*. Synthetic sites are minimal: each produces exactly what its answer key lists; realism matters on the real municipal sites. Every tracking ID in a synthetic site is deliberately invalid (for example `G-TEST-ICEBERG`, `000000000000000`). Pages call real third-party addresses, and the capture harness answers them with local stand-in scripts, so the same site always gives the same evidence. **A synthetic capture is invalid only if a page request had no stand-in**, because the evidence would then be incomplete. Other outside connections the browser attempts on its own are refused by a local proxy and listed in the capture file for the record; they do not affect validity. Any change to a shared stand-in means re-capturing every site. Municipal sites are captured in a separate mode with normal, real traffic: their real behaviour is what is measured. Layout of `data/synthetic/`: `sites/`, `stubs/`, `clickpaths/`, `specs/`, with the rules in its README.

## Capture of real websites

Everything after the capture depends on it: if the capture misses a cookie, no arm can find it. F1 does not show this, because F1 only says how well the arms judge the evidence they are given. The better the arms are, the more the whole project rests on the capture. So far it has been tested on our own synthetic development sites only. Real websites are harder, and that mode is not built yet.

**The standard** *(29 December)*. The capture does not have to be perfect, and no claim is made about every website. It has to be reasonably reliable: a reasonable person who sees the results of the check would rely on it under normal circumstances. Three questions decide:

1. **Complete?** Does it record what a person sees in an ordinary browser?
2. **Stable?** Does a second visit give the same picture?
3. **Honest?** When it fails, does it say so?

**Practice sites** *(30 December)*. A capture for real websites cannot be built without trying it on real websites. Five Ontario municipalities serve for this.

- They come from the same population as the sample, so that the capture is built on the kind of site it is meant for.
- **How they are picked.** On the day of the draw, after the sample and the reserve lists are fixed, municipalities from the reserve lists are put in one random order, with the same seed as the sample. The first five with a website of their own are the practice sites, the next 10 are the sites of the gate, and any later round of the gate continues in the same order.
- No real municipal site is captured before the sample, the reserve lists and this order are locked.
- **Small groups are protected.** A group gives sites to this order only as long as its reserve list stays at least as long as its part of the sample. After that, its municipalities are skipped and stay on the reserve list. This holds for the practice sites and for the gate. Groups that could not give any site are named as a limitation of the gate.
- They are used only to build and repair the capture. No arm and no baseline judges them, they are not counted in any result, and they are never used again: not in the sample, not as reserves, not for the gate.
- Nothing seen on them changes the sampling rules, the rubric or the rules of the gate.
- The same passive rules apply, and nobody is named. A municipality without a website of its own, or whose site an ordinary browser cannot open, is replaced by the next one in the order. This is recorded, and it does not return to the reserve list.
- **The engineer does not know the sites of the gate before the gate,** so that the capture is not built to fit them. The researcher runs the draw. The seed, the sample, the reserve lists and the order are kept outside the project; the engineer receives only the five practice sites, and the sites of a gate round when that round starts.

**The capture gate** *(26 December; moved forward and completed 29 December)*. No website of the municipal sample is captured or judged until the capture has passed this check, or the fallback below applies:

1. The municipal sample and its reserve list are drawn and locked first. Then 10 other Ontario municipalities with their own websites, none of them a practice site, are picked at random from the reserve lists, in the order described above, and captured. They are taken off the reserve lists, so they are never judged and never enter the sample. A site that an ordinary browser cannot open either is replaced by the next random pick, and this is recorded; every other site counts. The same passive rules apply, and nobody is named.
2. A person opens the same sites in an ordinary browser, as close in time to the capture as possible, and compares: the banner and its buttons, the cookies, the outside companies contacted, and the text of the privacy page.
3. Each site is captured twice, and the two captures are compared. Real sites change between visits, so differences are explained, not just counted.
4. Every capture is marked complete or incomplete, with the reason. An incomplete capture is never judged as if it were complete.

**When one site passes.** All three must be true:

- the capture misses nothing that would change a finding under the rubric;
- the second capture gives the same picture: nothing that would change a finding differs, unless the website itself changed or shows different content from visit to visit, the ordinary browser shows this too, and it is written down;
- the capture is marked complete, and rightly so.

A site whose capture is incomplete and marked as such does not pass, but it is an open failure. A capture that missed something important and is marked complete is a **silent failure**.

**When the gate passes.** At least 9 of the 10 sites pass, and there is no silent failure.

**If it does not pass,** the capture is repaired and checked on 10 new sites from the reserve lists. Sites used before a repair do not count for the repaired version. Building and repairing together are limited to two weeks of work (see the risk table). If the gate has still not been passed then, but the capture before any choice meets the same mark when taken alone (9 of 10 sites, no silent failure), real sites are captured before any choice only. Otherwise no real site is judged.

**When.** After the pretest and before the freeze, with mid-February as the target. The capture for real websites is then frozen. If the gate takes longer, the freeze of the arms and the test do not wait for it, because the test results do not depend on it. The capture for real websites is then frozen when the gate has been passed or the fallback applies, and this is recorded as an amendment; but no site of the sample is captured before the gate has been passed or the fallback applies. The capture for synthetic sites is a separate mode and does not change because of this work, so that the pretest and the test set are captured in the same way.

**Confirmation later.** On the 16 sites that a person checks by hand, the capture is compared with an ordinary browser once more. This happens after the person has written down their own judgment from the bundle. For the comparison each site is captured again on the day of the browser visit; this extra capture is not judged by any arm. Nothing is repaired any more at that point. The report gives plain numbers for both checks, such as "9 of 10 sites, later 15 of 16", and counts only sites checked with the final version of the capture.

## Evidence bundle

The evidence bundle is everything an analyst may see about one site *(confirmed 11 December)*. The harness captures it once; every arm, the rule-based baseline and any person who checks receive the identical bundle. Nothing outside the bundle may be used.

| Part | Contents | Used for |
| --- | --- | --- |
| Notice | Privacy notice as plain text, headings kept, sentences numbered | R1, R2, R3, R7 |
| Banner, first screen | Banner text; each control with its type (button, link, text) and label; a screenshot | R6 |
| Before choice | Cookies present at the click; third-party requests from load until the click | R3, R4, R7 |
| After Reject | Requests after the click; cookies left at the end | R3, R5, R7 |
| After Accept | Requests after the click; cookies left at the end | R3, R7 |

Each cookie and domain carries a plain-language description from the fixed reference list: the company that runs it and what that company says it is for, or "No description available". Descriptions state facts, never judgements such as "essential" or "tracking". Not in the bundle: source code, labels, answer keys, click paths. Format: one JSON file plus the screenshot, hashed at capture; for a person who checks, the same JSON is shown as a readable page. Synthetic bundles may be published after the runs; municipal bundles stay in the git-ignored `runs/municipal/`.

**Bundle wording and details** *(12 December)*. Notice sentences are cited by ID (`notice#S12`), not line number. After-click tables say what the browser **held** at the end of the visit ("your browser held a cookie called `_fbp`"), never when a cookie was set, because the capture records presence, not timing. Banner controls of other kinds (for example a checkbox) are recorded with their own type. **Pilot check (closed):** the early plan was to make the test sites harder if arm A scored near the ceiling on the development sites. This was done in December, before the brief was frozen on 25 December. The later result of 0.98 is handled by the pretest, not by another change of the brief.

**Pilot: noise and effort checks** *(planned 14 December; done 28 December)*. Two questions had to be settled before the pretest: how much F1 varies when nothing changes, and whether medium effort is enough. Arms A and B each judged dev-10 to dev-14 (27 planted problems) three times at high and three times at medium effort. Two rules were fixed before the scores were opened:

- **Number of runs:** if the highest minus the lowest F1 of the three runs at high effort is 0.04 or more in either arm, both arms get five runs per site instead of three.
- **Effort:** both arms stay on high, unless the mean F1 at medium is at least as good in both arms.

| | F1 of the three runs | Mean F1 | Highest minus lowest | Failed runs | Cost |
| --- | --- | --- | --- | --- | --- |
| Arm A, high | 0.9811, 0.9811, 0.9811 | 0.9811 | 0.000 | 0 of 15 | US$1.27 |
| Arm A, medium | 0.9615, 0.9412, 0.9811 | 0.9613 | 0.040 | 1 of 15 | US$1.04 |
| Arm B, high | 0.8889, 0.9057, 0.8889 | 0.8945 | 0.017 | 0 of 15 | US$0.85 |
| Arm B, medium | 0.8889, 0.8889, 0.8889 | 0.8889 | 0.000 | 0 of 15 | US$0.71 |

**Decision: three runs per site and high effort, for both arms,** in the pretest and the test. No decoy was flagged. The failed run was an answer that did not fit the answer format; Anthropic no longer guarantees the format for its 5.6 models (announced 21 December). Such a run is billed, counts as failed and is not repeated.

**Review of false positives** *(decided 14 December)*. Every test-set false positive is reviewed by the researcher, with a second person if one is found, blind to which arm produced it. Only two corrections are allowed, both applied to all arms and logged: an unplanned issue that clearly meets the rubric is added to the key; a planted issue shown to be wrong is removed. A finding judged arguable after the run stays a false positive in the main result, and the count of such findings is reported per arm. The only neutral category is the borderline cases written into the key before any run. Results are reported both before and after review. **The result before review is the main result** *(26 December)*; the result after review is shown beside it.

**Application addendums (exploratory)** *(decided 14 December)*. For information only, not part of the main result. The same findings are re-scored with no new runs and no tuning: *law-firm mode* keeps only findings at confidence 0.9; *self-protection mode* keeps all findings. Thresholds are fixed here, before any test result. A flag means "worth consideration", never a legal finding.

## Metrics and thresholds

The site, not the run, is the unit of analysis. Arms A and B run three times per test site *(confirmed 10 December)* and the baseline once. On real websites each arm runs once. The main result comes from the test sites only.

| Metric | What it measures | How |
| --- | --- | --- |
| Precision, recall, F1 | Real issues found versus false ones | Per issue type and overall, with 95% bootstrap confidence intervals over sites |
| False-signal rate | How often legitimate features are flagged | Share of planted false signals reported as issues |
| Evidence accuracy | Whether the cited evidence actually supports the finding | Hand-checked on a random sample of findings |
| Consistency | Agreement across repeated runs | Agreement statistic across the three runs |
| Calibration | Whether stated confidence matches actual accuracy | Brier score on findings with confidence |
| Agreement of the two models | Whether they find the same problems and make the same mistakes | Run 1 of arm A is compared with run 1 of arm B, and so on. Items that occur in both arms, divided by items that occur in at least one; separately for correct findings, missed problems and false alarms. Two false alarms are the same if type and location match under the matching rules. The counts are always shown. A pair without any item gets no ratio, and the mean uses the other pairs |
| Cost and time | What a result costs | Tokens, dollars and seconds per site |

**Success thresholds** *(10 December; the parts on arm C removed 30 December; frozen before test runs)*:

- **Main metric:** pooled F1 on the held-out test set, with strict matching (see Scoring).
- **No hypothesis is tested.** Scores and differences are described with their 95% intervals. If the interval of a difference between two arms includes zero, the report says that no difference was shown, never that there is none.
- **Failed runs** *(19 December)*: when an arm's own run fails, the planted problems of that site count as misses, the site is left out of the false-signal rate, and the number of failed runs is shown. An arm with 20% or more failed runs is reported as unreliable.
- **Difficulty:** results are reported by difficulty level as well as pooled. The false-signal rate is always given with the number of decoys.
- **Quality and cost are reported separately** for every arm.
- **Three runs, one score** *(26 December)*: F1 is computed for each run over all test sites, and an arm's score is the mean of its three runs. The false-signal rate of arms A and B is also the mean of their three runs (28 December).
- **Intervals** *(26 December)*: whole test sites are resampled, keeping all arms and runs of a site together.
- **Failure limit** *(26 December)*: counted over all runs of an arm on all test sites.
- **Unacceptable:** any arm whose false-signal rate exceeds 20%, whatever its F1.
- No threshold changes after seeing results.

## Scoring

A deterministic Python script scores every arm against the answer key. No AI agent judges findings, so the system never grades itself.

**Unit:** a planted issue, meaning one issue type at one location on one site.

| Outcome | Rule |
| --- | --- |
| True positive | A finding matches a planted issue on both issue type and location |
| False positive | A finding matches no planted issue (except a borderline case written into the key, which is neutral), including any flag on a planted false signal |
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
| R2 Open-ended purpose | The sentence in the notice |
| R3 Undisclosed third party | The third-party domain |
| R4 Tracking before consent | The cookie name or request domain |
| R5 Rejection not honoured | The cookie name or request domain |
| R6 Unequal choice | The consent banner |
| R7 Claim contradicted | The claim's sentence and the contradicting cookie or domain |

**Accepted aliases** *(confirmed 11 December)*. One planted issue can show up in several places: a cookie and the domains that set or receive it. Each planted issue in an answer key has one primary location and a fixed list of accepted aliases, written before any run. A finding that matches the primary location or any alias is a hit; further matches on the same issue count once, under the duplicate rule. Anything else, apart from a borderline case written into the key, is a false positive. Example: dev-01 P2 (R4) = `_ga`; aliases `_ga_*`, `googletagmanager.com`, `google-analytics.com`.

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
2. **Invalid output is dropped as a whole, logged and counted** as a schema failure for that arm; it is never silently repaired.
3. **An empty list is valid.**

**Confidence.** *Definition:* the arm's own stated probability that a finding is true, meaning that the scoring script will count it as a true positive. *Method:* the number is stated by the model, not computed from model internals, because internal probabilities are not consistently available across both providers. Arms must use exactly one of four values: 0.9 when directly visible in the evidence; 0.7 when strongly suggested but interpreted; 0.5 when plausible but incomplete; 0.3 for suspicion only (confirmed 13 December).

**Confidence never affects F1.** Every valid finding counts in full, whatever its confidence. This blocks two kinds of gaming: choosing a cut-off after seeing results, and hedging to soften the cost of wrong findings. Confidence is judged separately by calibration: the Brier score (0 is perfect; always saying 0.5 scores 0.25) and a plot of stated confidence against actual accuracy by band.

## Ontario municipal sampling plan

Every item below is written into code and committed, with a timestamp, before the first municipal site is visited.

1. **Population.** The province's official [List of Ontario municipalities](https://www.ontario.ca/page/list-ontario-municipalities), which gives 444 (page read 26 December 2026). A dated copy of the list is saved with a checksum on the day of the draw, and that copy decides the number. Website addresses are looked up for the municipalities that are drawn. The home page may be opened to see whether a municipality has its own site; nothing about its privacy practices is noted at that point.
2. **Inclusion rule.** A municipality is included if it has its own website on its own domain. A municipality served only by its county's site is recorded as "no own site" and excluded; a page or section on another organisation's website is never assessed as a unit. The number of such municipalities found among those drawn is reported (confirmed 10 December).
3. **Sample size.** 80 sites *(confirmed 10 December)*, giving roughly ±10 percentage points of precision on a reported proportion at 95% confidence. 50 sites would give about ±13. Both figures allow for the small population.
4. **Stratification.** A random draw within tiers (single, lower, upper) and population bands, so large cities and small townships are both represented. The random seed is drawn once and recorded. Within each group, all municipalities are put in random order: the first ones are the sample and the rest are the reserve list, in that order.
5. **Missing sites** *(changed 26 December)*. Three attempts on separate days. If all fail, the next site on the reserve list of the same group (tier and population band) takes the place. The same applies to a drawn municipality that turns out to have no own site. An incomplete capture counts as a failed attempt. The report says how many sites were replaced, why, and from which groups. If a group has no reserve left, the place stays empty and this is reported. Reserves restore the number of sites; they do not fully remove the bias if the missing sites differ from the rest.
6. **What is captured.** The home page, the privacy page, and cookie and network behaviour in three captures, each in a fresh browser session: before any choice, after "Reject", and after "Accept". Nothing else.
7. **Arms.** The baseline, arm A and arm B judge every sampled site, one run each, so that no model family is left out (25 December). A failed run on a real site is left out of that arm's percentages, and the number of failed runs is shown.
8. **Human check, not the truth** (26 December). A person checks a random 20% of the sampled sites, 16 of 80, drawn with a fixed random seed from the final 80, with the same rubric and the same evidence bundle: the researcher, ideally with a second person. The researcher is not a lawyer, and his reading is not treated as the right answer.
   - Reported: how many of each arm's findings the person confirmed, and what the person noted that the arm did not report. If two people check, how often they agree is reported too.
   - Two groups are reported separately. R4, R5 and R6 rest mostly on facts that anyone can see in the bundle: cookies, outside companies, buttons. R1, R2, R3 and R7 also depend on reading the notice, so a person's opinion is less certain there.
   - Afterwards, the capture is compared with an ordinary browser on the same 16 sites (29 December; see Capture of real websites).
   - Not reported: F1 or any other accuracy score for real websites, and any statement that a website broke the law.
9. **Reporting.** Aggregate results only, such as "x% of sampled municipal sites set tracking cookies before consent". No site is named. The published percentages use the findings of the arm with the highest F1 on the test set; the others are shown beside them (26 December).
10. **Registration** *(changed 29 December)*. The sampling plan and its code are committed to the public GitHub repository before the draw. The seed is a long random value made by the computer (at least 128 bits), not a number chosen by a person; otherwise it could be guessed from the public code and the fingerprints. The seed and the drawn lists (sample, reserve lists, and the order for practice sites and gate) stay private, because anyone could otherwise work out which municipalities were sampled; their SHA-256 fingerprints go in the public research log on the day of the draw, which locks them. The whole plan is registered on OSF at the freeze, before any site of the sample is captured. Before that, only the practice sites and the sites of the capture gate are captured.

## Logging

Two logs, both main deliverables.

**Run log**: one JSON file per run, written automatically by the pipeline to runs/arms/<site>/ (confirmed 13 December); a combined JSON Lines file can be generated from these for analysis. Each record also holds the model the API reports serving, the request ID, the stop reason, and SHA-256 fingerprints of the prompt and rubric files. A schema failure, a truncated answer or a refusal is logged with the raw output and no findings, and is never retried or sent to another model. Only a call that returned no answer is repeated, and the log shows it. An explanation longer than two sentences is logged as a warning, not a failure.

| Field | Example |
| --- | --- |
| run_id, timestamp | `2027-03-04T15:02Z-a7f3` |
| arm, site_id, dataset, split | `B` (run 2), `test-12`, `synthetic`, `test` |
| model and version per agent | pinned model identifiers and effort level |
| prompt and rubric versions | `prompts@v0.3`, `rubric@v0.3` |
| evidence bundle hash | checksum of the captured evidence |
| findings | structured output, validated against the schema |
| tokens, cost, seconds | per agent and total: input and output tokens; cost from the provider's price list, with the list's date recorded |
| errors | any failure or timeout |

**Research log**: a dated Markdown file, written by hand. Each entry answers five questions: *what was I trying to learn, what did I do, what did I see, what did I decide, what is next?* Mistakes and dead ends go in too.

**Repository**: one public GitHub repository, kept separate from Help2Play. Before the first test run, the frozen question, rubric, thresholds and sampling plan are also registered on OSF (Open Science Framework), where they cannot be changed (decided 10 December).

```
iceberg/
  plan/            research plan, pre-registration
  data/            OPP-115, synthetic sites, municipal frame
  src/             capture, arms, scoring
  prompts/         versioned prompts and the rubric
  runs/            run logs (one JSON file per run)
  notebooks/       analysis
  RESEARCH_LOG.md  the research log
```

## What others can repeat

*(29 December)* The results should be checkable by someone who was not there.

| Part | Can it be repeated? |
| --- | --- |
| Scoring | For the pretest and the test set, yes: the arms' saved answers are published with the sites and keys after the test results are final, and can be scored again with the same script. For the development sites, no: their keys are private |
| Rubric, prompts, code, baseline | Yes. They are public and versioned, and every run log holds the fingerprints of the prompt and the rubric |
| Evidence of the synthetic sites | Yes. The capture uses local stand-ins, so the same site always gives the same evidence. The pretest and test sites, their keys and the names of the writer and reader models are published after the test results are final |
| Answers of arm A | In part. Anthropic keeps this model version fixed, but two runs can still differ, and the model will be withdrawn one day |
| Answers of arm B | Less. OpenAI lists no fixed version, so the same name may stand for a changed model later. Each log records which model answered |
| Real websites | The method, not the visit. Websites change. The captures are kept privately, because they would show which municipalities were sampled |

## Version and change control

The plan is fixed before any test-set data or any site of the municipal sample is seen, so that it cannot be adjusted to the findings (decided 10 December). The five practice sites and the 10 sites of the capture gate are captured earlier; they are not part of the sample.

| Stage | What may change | How changes are recorded |
| --- | --- | --- |
| **Working plan (now, v0.5)** | Arms A and B are final from the approval of v0.4. The brief no longer changes either. From the draw of the municipal sample on, the sampling plan, the drawn lists and the rules of the capture gate no longer change. Other parts may still change. | A new version number, a line in the list of changes, and a note in the research log |
| **Freeze (v1.0), with arms A and B, before the engineer sees any test site** | Nothing after this point without an amendment | Approved by Nick before any test-set run and before any site of the municipal sample is captured; exported, committed to GitHub with a tag, and registered on OSF |
| **After the freeze** | Only through numbered amendments | Original text is never edited silently. Each amendment is added to an Amendments section at the end of this plan |

**Each amendment records:** its number and date; what changed, quoting the original text; why; and whether it was made **before or after** seeing any test results. An amendment made after seeing results is labelled **post hoc**, and where possible the results are reported both with and without it.

**Regular check against this plan** *(25 December)*. The work must not drift away from the plan, and the plan must never be rewritten at the end to fit the results.

- The researcher and the research partner compare the plan with the actual work every few days, and always before a freeze, before a paid pilot and before any result is written up.
- Three questions: Are we still answering the same question? Does anything we do contradict the plan? Has a decision been made that the plan does not show?
- A mismatch is settled the same day: either the work returns to the plan, or the plan changes now, with a new version number and the reason in the log.
- There is one current version, in the project's `plan/` folder. Git keeps the older ones.

## Roadmap

| When | What |
| --- | --- |
| December 2026 (done) | Rubric v0.3, 19 development sites, capture and bundle for synthetic sites, baseline, arms A and B, pilot checks, scorer, package checker, frozen test-set brief |
| 29 and 30 December 2026 (done) | Pretest written, checked, built and run; arm C is not built |
| January and February | Municipal sample and reserve lists drawn and locked; capture mode for real websites built on local pages and, after the draw, tried on five practice sites; capture gate, by mid-February |
| January and February | The 30 test sites written and checked; freeze of arms A and B, of this plan (v1.0) and, if the gate is done, of the capture for real websites |
| March | Test sites built, captured and run; results; prototype and log ready |
| March and April | OPP-115 side check; municipal sample captured and judged; report |
| May | Demo |

The dates are estimates. The order is fixed: nothing in a later step starts before the step it depends on. If time gets short, the test set comes before the capture gate. The dates are checked again on 17 January.

## Risks and drift guards

| Risk | Sign it is happening | Guard |
| --- | --- | --- |
| Drifting into product-building | Styling test sites, building a UI or dashboard, adding users or logins | Test sites stay plain static HTML; output is files and notebooks only |
| Help2Play patterns returning | Next.js, Supabase or feature lists appearing in ICEBERG | The Help2Play wall; separate repository |
| Circular ground truth | Rules, keys and arms all shaped by the same people and models | Test sites written by a model outside all arms and checked by another one, also outside all arms; OPP-115 as independent data |
| Home advantage of arm A | Its lead shrinks on sites that no Claude model wrote | Neutral writer and reader for the pretest and test sites; the comparison is fixed in advance (see Home advantage) |
| The work and the plan drift apart | Decisions in the log that the plan does not show | The regular check above |
| The test shows little, because both arms are near the highest score | Scores on the test set close to those of the pretest | Reported as it is; the sites are not made harder afterwards. The human check on real websites gives an impression of how the arms do on harder material, but no score |
| Moving the goalposts | Changing thresholds or the rubric after seeing results | Freeze and timestamp before test runs; log every change |
| The capture misses things on real websites | Differences from what a person sees in a browser, or between two captures of the same site | The capture gate, before the freeze; every capture marked complete or incomplete; a second check on 16 sites |
| Capture of real websites takes too long | Browser automation problems dominating the log | Test-set results stand alone; cap this work at two weeks. If clicking real banners is not reliable by then: synthetic sites stay fully automated; real sites are captured before any choice only (R3, R4); R5 and R6 are measured on synthetic sites only, and the limitation is reported (confirmed 10 December). R1 and R2 are not affected; R7 is judged from the first capture only |
| Too few sites for clear results | Very wide confidence intervals | Call v0 a pilot; report intervals honestly |
| Cost overrun | Spend per run creeping up | Estimated running API budget of about US$100 per month started, from 1 January, with up to 20% tolerance (confirmed 10 December); cost logged per run |
| Legal or ethical exposure on real sites | Any temptation to name a site or go beyond passive capture | Aggregate reporting only; passive capture only; advice before any publication |

## Changes since v0.4

Version 0.4 is kept in Git. The changes were made on 30 December, **after** the scores of the pretest were opened, and before any test site was written, any municipality was drawn or any real website was captured. The question for the case without arm C, the rubric, arms A and B, the frozen brief, the test, the limits for false signals and failed runs, and the pass mark and checks of the capture gate are not changed.

| Part | v0.4 | v0.5 |
| --- | --- | --- |
| Pretest | To be done | Done; result added |
| Research question | Whether two companies' models judge better together; a second question if arm C is not built | The second question, word for word |
| Arm C, H1, H2, H0 and their thresholds | Described in full | Not built and not tested; a summary in "How the design got here", with the full text in v0.4 |
| How the design got here | Not needed | New section: the design until 30 December with its diagram, why the pretest was run, the decision, and what it changed |
| Diagram of the current design | Three arms | Two arms, two modes of the capture, practice sites, capture gate |
| Metrics | Shared errors of arms A and B, not defined exactly | Shared correct findings, missed problems and false alarms, with a formula. If no difference between two arms is shown, this is said and not called equality |
| Real sites for building the capture | Not stated | Five practice sites, drawn at random from the Ontario reserve lists after the sample is locked; never judged, never reused |
| Sites of the gate | Drawn before the gate | Drawn on the day of the draw, in one order with the practice sites; small groups protected; the engineer learns them only at the gate |
| Draw | Who runs it was not stated | The researcher; a long random seed; seed and lists outside the project |
| Moving pretest material out before arm C | Required | No longer needed |
| Empty reserve list | Not stated | The place stays empty and is reported |
| Second model version | "About the design rather than one model" | Shows only whether the scores depend on one version |
| Roadmap, risks, costs | With arm C | Without arm C; the draw comes before the first capture of a real website; next check of dates on 17 January; test set about US$15 |

## Changes since v0.3

Version 0.3 is kept in Git. The changes were made **after** the results of arm B and the pilot on the development sites (28 December), and before any pretest or test site was written. The hypotheses, the pretest rule, the thresholds, the rubric and the frozen brief are not changed.

| Part | v0.3 | v0.4 |
| --- | --- | --- |
| Arm B | Not built | Built and measured; final with this version |
| Effort level | Open until the pilot | High for both arms |
| Runs per site | Three, or more after the pilot | Three |
| Batch processing | Where available | Not used |
| False-signal rate of arms A and B | How the runs are combined was not stated | Mean of the three runs |
| Home advantage | Named as a weakness | Own section, with a comparison fixed in advance |
| Capture gate, time | After the test results | Before the freeze, by mid-February |
| Capture gate, pass mark | To be written before the freeze | 9 of 10 sites, no silent failure |
| Capture on the 16 sites checked by hand | Not compared | Compared with an ordinary browser |
| Municipal sample | Drawn after the test results; OSF registration before the draw | Drawn before the gate; plan and code public on GitHub before the draw, OSF registration at the freeze, before the sample is captured |
| Findings about a single municipality | Steps for private notice, the privacy commissioner and later naming | Not decided, not part of this plan. Public results still name nobody |
| What others can repeat | Spread over several sections | Own section |
| Material moved out before arm C | Sites, captures, bundles, run logs | Also the specs and the engineer's notes |

## Changes since v0.2

Where v0.4 changed something again, the table above decides. Version 0.2 was approved on 26 December in the morning and is kept in Git. The changes were made **after** the first result of arm A with Sonnet 5.6 (F1 0.98 on the development sites), before arm B was built, and before any pretest or test site was written.

| Part | v0.2 | v0.3 |
| --- | --- | --- |
| Layers of the work | Development, test | Development, pretest, test |
| Arm C | Always built | Built only if the better of arms A and B scores 0.95 or below on the pretest |
| If arm C is not built | Not foreseen | H1, H2 and H0 "not tested"; the question about one agent, the rule script and the agreement of the two models |
| When arms A and B are final | At the freeze | Before the pretest |
| Engineer and unseen sites | Sees none before the freeze | Builds the pretest sites earlier, in a separate session; still sees no test site before the freeze |
| Log of the unseen sites | Not described | Private log per set, sealed with a fingerprint |
| Site that fails | Replaced | Replaced under the same number, logged as attempt 2; the engineer may send a spec back twice |
| Order of script and reader | Not described | Script first, then reader, then script again |
| Freeze | Around 31 January | Before the engineer sees any test site; estimate February |
| OPP-115 and preparation of the municipal sample | February | After the test results |
| Models | OpenAI's price and shutdown date to be confirmed | Confirmed on OpenAI's own pages |

## Changes since v0.1

This table compares v0.1 with v0.2. Where a later version changed something again, the newer table decides.

The changes of 25 and 26 December are one round of editing, so they share one version number.

All changes were made before any test site was written and before any test result. They were made **after** results on the development sites were seen: the results of 21 and 22 December, about 0.93 for arm A on nine sites, so the brief was made harder, as the pilot check in v0.1 foresaw. A rerun after the brief was frozen gave 0.92 on all 19 sites, with no false alarms. The arms were redesigned before arms B or C were built. The earlier arm B was estimated at about six times the cost of arm A, and that estimate was known when it was replaced.

| Part | v0.1 (10 to 14 December) | v0.2 (25 and 26 December) |
| --- | --- | --- |
| Architecture | Described in several sections | One section with a drawing, and the steps for test sites and real websites |
| Question | A team of specialised agents against one agent | Two companies' models together against each one alone |
| H1 | Agency beats arm A by 0.05, at most three times its cost | Arm C beats arm A **and** arm B by 0.05, which is stricter, at no more than four times their average cost, which is easier to pass |
| H2 | The gain comes from specialisation, not a second look | Checking each other's work is better than adding up two separate results. This is a different hypothesis. Quality only |
| Word "baseline" | Arm A | The rule-based script; arm A is called "one agent" |
| Outcome rules | A small gap between "supported" and "inconclusive"; not stated how three runs become one score | The gap is closed; the calculation is written down |
| Evidence table | R7 only after Accept | R7 can use any of the three visits, as in the rubric |
| Arm B | Arm A plus a blind check by a second model | One OpenAI agent alone |
| Arm C | Two or three specialists, a head and a watchdog | Judgment by one company's agent (arm A or B), challenge by the other company's, decision by the first; in both directions. No specialists by topic |
| Fairness between companies | All first findings and final decisions by Claude | Both companies judge, challenge and decide equally often |
| Rubric | v0.1, written out in this plan | v0.3; the rubric file decides and the plan only summarises. v0.2 defined a tracking request, required a stated purpose, confirmed that cookies left after Reject are R5, and excluded button size from R6 (colour was already excluded). v0.3: a sentence that only denies using a service does not cover it. That question came up through false alarms of arm A on a trial site |
| Development sites | About 10 | 19, five of them held out from tuning |
| Test sites | 1 to 2 decoys per site; one possible builder named | More planted problems and decoys, mostly high difficulty, a separate reader and a checking script |
| Outside services kept for the test set | 2 to 3 that never appear in development | Changed; some also appear on development sites that are held out from tuning. Details after the runs |
| Failed runs | Logged, not scored in detail | Rules fixed on 19 December; for the steps of arm C on 26 December |
| Who does what with test sites | The researcher builds, captures and approves them, writer sessions with chat training off; a second person checks six | The engineer builds and captures them after the arm freeze; a script and a separate reader check all 30 |
| Answer keys | Written by the generator from the spec | Written separately, before any arm runs |
| Order of work | Freeze in early March | Arms frozen around 31 January, before the engineer sees any test site |
| Which result decides | Not stated | The result before the review of false positives |
| Limits | Cost limit in H1 only; 20% false-signal limit stated separately | False-signal and failure limits also block H1 and H2 |
| Real websites, runs | Three runs per site | One run; arm C runs once in each version, on every site |
| Real websites, checking | Hand labels used to estimate the arms' accuracy | A human check, reported as agreement; no accuracy score |
| Real websites, capture | No check before use | The capture gate |
| Real websites, missing sites | Never replaced | Replaced from a reserve list drawn at the same time |
| Cost limit in H1 | Three times arm A | Four times the average of arms A and B; the old limit is still reported |
| Repeating a run | Not stated in one place | Only when no answer came back |
| Models | Claude Sonnet 5.5; OpenAI model open | Claude Sonnet 5.6 and GPT-6.2 Sol, the same class and price (OpenAI's price to be confirmed) |
| Published percentages for real websites | Arm not stated | From the arm with the highest F1 on the test set |
| Budget | 70% Anthropic, 30% OpenAI | About half and half |
| Second labeller | Required before keys are frozen | Not required for test sites; a second person wanted for real websites |
| Real websites | Arms not specified | Baseline and all three arms |
| OPP-115 | January, split into tuning and test parts | February, as a side check, not used for tuning |

## References

- Wilson, S. et al. (2016). The creation and analysis of a website privacy policy corpus. *Proceedings of ACL 2016*. Source of the OPP-115 corpus.
- Martin, L. (2026, 8 December). Unhobbling agent harnesses. claude.dev blog, https://claude.dev/blog/unhobbling-agent-harnesses/ (accessed 13 December 2026; archived copy: https://web.archive.org/web/20261213114556/https://claude.dev/blog/unhobbling-agent-harnesses/). Grey literature (practitioner blog, illustrative toy benchmark): reports that fixed teams of specialist agents often cost more without beating a single agent. Background reading on whether more agents help, not evidence.
