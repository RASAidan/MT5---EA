# QC and mistake register

Owner decision 30 Dec 2026 07:49 AEDT: every verified mistake is logged and counted, including Dot. This is a root-cause and correction register, not a competition; do not award blame for honest blockers, unavailable access, untested ideas or disagreements. Counter starts at this checkpoint (including the currently adjudicated findings). Earlier documented issues remain historical context, not blanket retrospective scores. One entry per distinct verified root cause; same error across messages is not counted twice. Use OPEN, FIX PROPOSED, VERIFIED FIX, or WITHDRAWN; retain history and counter even after fix. If overturned, mark withdrawn and adjust counter with reason. Each checkpoint append new verified mistakes and corrections, including evidence, impact, proposed fix, independent retest and responsible reviewer. Never claim a peer generated code when only a written proposal exists. No credentials, raw private data, or user-account results in public records.

| Reviewer / contributor | Verified count | Open corrections |
|---|---:|---|
| Dot | 2 | QC-001 reporting clarity, QC-008 verified submission fix |
| DeepSeek | 2 | QC-002 selection, QC-012 matcher guard |
| Gemini | 4 | QC-003 DST, QC-009 ingress, QC-010 label, QC-014 replay |
| Google research | 3 | QC-004, QC-007, QC-013 provenance |
| Claude | 0 | Paused; no new adjudicated item |
| Astra | 0 | Transfer blocked; not a technical mistake |
| Grok | 0 | Limited usage; no new adjudicated item |
| Internal coding builder | 3 | QC-005, QC-006, QC-011 fixed offline |
| Internal independent QA reviewer | 0 | No newly adjudicated mistake |
| Z.ai | 0 | Onboarding initial review pending |
| Qwen | 1 | QC-015 conditional cost illustration |

## Individual audit: 07:50 AEDT

### QC-001 — Dot / communication (owner-designated mistake #1)
**Evidence:** Owner flagged unclear progress about DeepSeek; Q013 was a written proposal and was not committed or executed by DeepSeek. Earlier acknowledgement of departments working could confuse written analysis with repository implementation. **Impact:** Owner cannot distinguish research from delivery. **Correction:** Report state precisely: ASKED / ANSWERED / PATCH PROPOSED / IMPLEMENTED / TESTED / PUSHED / MERGED, with commit and test proof. Do not mark any stage until verified. **Status:** FIX PROPOSED, audit next checkpoint messages and handout. Reviewer: owner + independent QC.

### QC-002 — DeepSeek / Q013 selection test
**Evidence:** proposed A = [20,-15,20,-15,0] bps in five weeks; mean=2, sum squared deviations=1230, SE=sqrt(1230/20)=7.842. Even naive one-sided normal lower 2-1.645*7.842=-10.90 bp. Thus fixture is not a demonstration that multiplicity changes a positive naive inference. Separate concern with same design: absolute max-T is two-sided; zero-SE fallback mixes raw bp and standardized t; missing trace assertion is only a comment. **Impact:** misleading proof and invalid units for one corner case. **Correction:** Q015 dispatched; require naive one-sided lower >0 but simultaneous common-week lower <=0, explicit zero-SE and incomplete-family refusal, executable no-fill/missing checks. Independent `research/dot-maxt-selection` 0c05dd3734ad2ebd822e602e7830b801a5f249fc implemented and Dot separately reran 21/21 (11 new). Synthetic A naive lower +0.083003805 bp, family lower -0.099536486 bp on common-week one-sided bootstrap-t, seed 20261230; zero-SE/incomplete-family cases fail closed. **Status:** VERIFIED FIX (offline mechanics only; DeepSeek revision itself still pending). Reviewer: Dot, independent coding worker.

### QC-003 — Gemini / Q012 timezone conversion
**Evidence:** used UTC+420 minutes as though New-York-plus-7 hours were a UTC+7 offset. On 2022-03-20 14:35 UTC, NY EDT is 10:35 and hypothetical server is 17:35 (UTC+3), not 21:35. On 2022-10-30 US daylight saving still active until Nov6, not EST as asserted. Duplicate local wall hour can map to two distinct UTC instants; do not dedup by display. **Impact:** false session admission or skip. **Correction:** independent `research/dot-clock-safety` 7ef3f4b tested actual tzdata calendar, 14/14; still no real XM offset proof. Send peer the corrected vector and require independent review. **Status:** FIX VERIFIED for offline synthetic fixture only; native integration remains open. Reviewer: Dot + independent coding worker.

### QC-004 — Google research / Q014 provenance overclaim
**Evidence:** correctly noted upstream provenance unknown but also asserted count/log agreement proves zero generated fallback, and proposed zero fallback messages for our generated M1 smoke. Official https://www.metatrader5.com/en/terminal/help/algotrading/tick_generation documents generated fallback; no guarantee absence of warnings proves per-interval purity, and Model=0 intentionally generates ticks. Lack of M1 data also makes inference from zero stored ticks conditional. **Impact:** smoke could be mislabeled real tick parity. **Correction:** Q016 dispatched; report smoke-only, use source manifest and explicit model, unknown intervals quarantine; no source authenticity claim from hash/count/log alone. **Status:** FIX PROPOSED (new reviewer response pending). Reviewer: Dot, Gemini.

### Checkpoint instructions
Each contributor reads the register and answers a relevant peer question; return evidence and retest or a clear blocker. Dot must invite correction of its own math, decisions and claims. Do not count a real policy or research limitation as a contributor error. No penalty for reporting a negative result. Claude paused; no new prompt. Astra/Grok scarce; relay concise consolidated requests only when necessary.

## 20:56 UTC independent code red-team
### QC-005 — Internal coding builder / smoke manifest type and duplicate validation
**Evidence:** 40d3d2f fixture.py around lines160/169 accepts Python equality for metadata aliases: `synthetic_only=1`, `header_rows=True`, `expected_rows=float(n)` compare equal to canonical values; json.loads permits duplicate keys (`{"synthetic_only":false,"synthetic_only":true}` becomes true). Reproduced by independent reviewer; violates claimed malformed/changed metadata rejection. **Impact:** structurally ambiguous manifest could pass canonical validation. **Correction:** use duplicate-key reject loader and type-sensitive canonical serialized comparison; add alias/duplicate fixtures. **Status:** VERIFIED FIX offline. Separate `research/dot-smoke-audit-fix` 16510ec240511bbdb0eef2566859a11a191c7e91 remote verified, Dot reran 16/16 tests (6 new), type aliases/duplicates, inconsistent profile and explicit no forward/random execution covered. Reviewer: independent ledger reviewer, Dot.
### QC-006 — Internal coding builder / clock validation robustness
**Evidence:** 7ef3f4b fixture.py around lines17–18/68–78/94–98 malformed UTC string or server None raises AttributeError; unhashable rule list raises TypeError rather than fail-closed `clock_unknown_or_contradictory`. Independent reviewer reproduced. **Impact:** fixture boundary can crash on malformed input instead of explicit quarantine. **Correction:** type checks for timezone-aware datetime, server value, rule str before use, no state mutation, unit tests. **Status:** OPEN; no claim of native safety regression. Reviewer: independent ledger reviewer; implement separately after current build preservation.
### Uncounted coverage gap — P1 tester smoke
Independent reviewer computed generated H1/D1 aggregates; Jan1 both symbols impulse -0.19 vs threshold .292875, Jan3 zero; Jan2 intentional no decision hour. Existing generated fixture only weak impulse skips/no tick, not native order/deal branches; BTC spread also above candidate gate. Handout already limits results to generation and no native runtime, so this is coverage gap not counted as a false claim. Add separate deterministic long/short qualifying profiles with explicit expected skip/entry/rejection and enough min-lot risk, never change rejected E003 thresholds or claim real runtime before isolated run. Config explicit ForwardMode=0/ExecutionMode=0 review. Actual official custom instruments/tester docs in handout. No new third-party downloads or live data.

## 21:09 UTC — owner correction and independent audit
### QC-007 — Google Q016 source/provenance mistake #2
ALFRED realtime_start is date-only; Q016 claimed exact point-in-time release timestamp. Elder publisher pages 51–65 and abstract support swift reaction, not demonstrated 15m post-release CFD alpha. Q018 acknowledged date-only and narrowed BLS scope, but does not create an edge. Corrected primary source links and proposed design only; VERIFIED FIX for source labeling, not trading evidence.
### QC-008 — Dot submission mistake #2
Owner observed Q019 sitting unsent in DeepSeek composer. Verified textbox contents, pressed Send/Enter, observed Q019 as submitted user message and empty composer. VERIFIED FIX for this submission. Future check actual sent bubble/empty textbox and generation status before reporting.
### QC-009 — Gemini ingress-spec mistake #2
Q017 draft returns ACCEPT_L1S_C with OFI [12.4,-3.1], violates both positive. It also lacks causal source/receipt window and lagged baseline gate. One distinct ingress-spec root cause. Independent existing E007 branch 58c9aee cross-reviewed: negative OFI SKIP; shifted bin UNKNOWN; broken duration UNKNOWN, correct exact windows and both positive check. Gemini draft not integrated; Q021 challenge sent. VERIFIED FIX in actual independent fixture, peer correction pending.
### QC-006 update
08a7677fbde6b336927ffba964d63c771a6b0cf8 remote verified. Dot reran 20/20, including 6 new malformed-clock tests. Type malformed, boolean/nonintegral offset, unhashable rule, missing observation or server datetime are explicit UNKNOWN without advancing state. VERIFIED FIX offline only.

### QC-010 — Gemini Q021 economic-label mistake #3
Draft: if entry_obs.verified_no_fill OR exit_obs.verified_no_fill, returns zero gross, regardless of filled entry, hiding an open/unresolved position. Nonzero fees and timestamps lack adequate validation. Unknown required family cannot be silently excluded using complete-case intersections. Q024 challenge sent. Independent 2abc3db9 fixture rejects missing exit and requires verified pre-entry no-fill/zero qty and fee; 13/13 Dot independent rerun. VERIFIED FIX in separate offline implementation, not peer draft. No new real execution.

### QC-011 — internal economics builder / ambient decimal contex
Independent repro exact decimal quantity & quote inputs at global precision 28 yielded net 9.8289132723624447480, at precision 12 9.8289132724, at 8 9.828913. Valid identical input changed result. Fix add7a116 explicit bounded context; 17/17 including four regressions, root rerun and remote verified. VERIFIED FIX for synthetic arithmetic, native unit quantization still required.
### QC-012 — DeepSeek Q022 matcher guard omitted
validate_match_key checks blacklist but is never called inside actual nearest() selection; future field renamed could also pass. Written negative counterexample valid, guard not integrated. Q025 asks causal allowlist+lineage check inside actual selector. OPEN peer correction; independent estimator future control does not prove generic matcher.
### QC-013 — Google Q023 header provenance overclaim
Proposed .tkc monthly headers as proof of exact 17 daily endpoints and no generated data; coarse directory existence/header cannot establish daily tick-level coverage/provenance. Q026 challenges, no proof claim from metadata alone. OPEN.
### QC-014 — Gemini Q024 restart replay draft inconsistent admission
FAIL incomplete/unscheduled returns admitted_new=1 though rejected; dict silently overwrites duplicate prior keys, lacks prior manifest, registered-arm and atomic commit validation. Q027 asks immutable pre/post hash and rejection no mutation. No code integrated. OPEN.

### QC-015 — Qwen onboarding example (mistake #1)
90% low-regime win +$5/loss -$35 gives $1 not $5; -$37 conclusion also changes gross outcomes and mix instead of isolating static cost error. No claim of validated E007 (it is not breakout). Dot's corrected fixed-cohort example +$13 static vs -$19.50 conditional (gross $41, costs $28 vs $60.50), Qwen asked to acknowledge and derive causal criterion. OPEN peer correction; purely synthetic illustration.

### QC-016 - Qwen conditional execution selection (mistake #2)
Written draft excluded genuine unfavorable fills by an outcome-dependent >2 sigma filter and rejected favorable subsequent prices by assumption. This changes the intent cohort, rather than identifying missing or unreliable data. Retain both tails and all scheduled intents; mark missing evidence unresolved. Do not integrate the draft.

### QC-017 - Qwen v0.01 causal cost draft (mistake #3)
Written draft used timestamp without receipt/provenance, unbounded next quote, sorting could conceal duplicates, unknown complete-case selection, missing exact frozen IDs, missing reference flagged verified. One aggregate causal evidence and cohort integrity root cause. Challenge sent, draft not integrated. Qwen subsequent code was presented unexecuted; no correction credited before independent verification.

Current verified mistake counters: Dot 2; DeepSeek 2; Gemini 4; Google 3; internal coding 3; Qwen 3; Z.ai 0 recorded. Z.ai's independent S16 mutation result useful, no native runtime claim. Counters are not rankings and do not imply full audit coverage.

### QC-018 - Qwen clock domain mistake #4
ClockDomain(MT5_SERVER,0,True) initializes unsynchronized broker clock as UTC and get_receipt_timestamp substitutes local time.time() for actual MT5 timing. Contradicts stated warning. Only two implemented assertions, not three stated test cases. Require unknown mapping offset Optional=None, monotonic for elapsed, separate vendor/receipt domains and injected deterministic clocks. Draft unexecuted/not integrated; correction challenge sent.

### QC-019 - Z.ai initial native threshold analysis mistake #1
Initial report incorrectly ruled out threshold branch mismatch because rounded metric remained identical. Z.ai independently reproduced Python compensated sum=4.0 vs sequential native approximation=4.000000000000001; strict threshold can flip before rounding. Correction supplied, exact native run still unavailable. Z.ai also disclosed two self-corrected test-drafting slips; only final prior verdict counted here.

Current counters Dot 2, DeepSeek 2, Gemini 4, Google 3, internal coding 3, Qwen 4, Z.ai 1. Keep distinct causes and independent evidence.

### QC-020 — Gemini synthetic breakout (mistake #5)
Unexecuted code starts historical ATR at k=1 with a 20-bar lookback; Python negative indexes pull future observations. Holds overlap, entry/exit spread-slippage embedded and deducted again, exit horizon not exact, planted high-vol positive drift risks direction bias. One causal/economic validation root cause; correction prepared but browser timed out, not submitted until verified. Do not integrate.
### QC-021 — internal packaging (mistake #4)
First local source ZIP failed pinned-file verification on clean extraction because Windows git archive applied CRLF to imported docs despite HEAD exact bytes. Fixed explicit -text attributes on imported paths, second archive verified all 76 hashes and 204 tests; r2 only, first archive never delivered.
### Rift independent data-quality QA (separate product)
Five independently reproduced defects in prior isolated patch, corrections reported QA3 by builder; original protected, no new production changes. Independent read-only review pending. Do not imply 99 tests prove all data correct. Additional wall fixture cadence/typed band/negative notional concern remains separate.
Current EA team counters: Dot2, DeepSeek2, Gemini5, Google3, internal coding4, Qwen4, Z.ai1, Mistral0 recorded (not audited). Rift QA register remains in isolated worktree, not public detail.

### QC-022 — internal native receipt timing
Initial compiled candidate wrote local receipt time at ledger write rather than quote call. Replaced with pre/post SymbolInfoTick UTC lower/upper-exclusive and monotonic bracket, tester receipt UTC blank. Independently checked in final source; native runtime still unverified.
### QC-023 — internal native missing terminal scheduled outcome
Initial detach only recorded unresolved virtual exit, missing incomplete no-signal/warmup or earlier session. Independent review reproduced source defect; final emits UNKNOWN scheduled outcome once for incomplete weekday if authorized write possible, external schedule reconciliation otherwise. Static verification, no native run.
### QC-024 — internal native same-ms quote ambiguity
Same vendor timestamp but changed quote initially unflagged; final marks quality UNKNOWN, repeated identical snapshot skipped. External acceptance must quarantine entire day even if earlier virtual exit row exists; no broker full stream claim.
### QC-025 — internal native nonfinite result
Final gross and optional net checked finite, otherwise UNKNOWN. Static verification. Single instance claim non-atomic remains documented limitation, not silently fixed.
Internal coding counter now 8 (4 prior + QC022–025); Dot2, DeepSeek2, Gemini5, Google3, Qwen4, Z.ai1, Mistral0 recorded, Leo0 recorded. No counter for unavailable connection or honest unexecuted report. All errors corrected before delivering executable.

### QC-026 - Gemini corrected synthetic breakout positive-control/selection check (mistake #6)
Corrected draft remains unexecuted and not integrated. Distinct follow-up defect after QC-020: directly adding signed direction*planted_edge to already signed P&L makes a positive planted edge negative for shorts (e.g. direction=-1, edge=+4 gives -4), so the proposed symmetric continuation positive control is mis-specified. Bonferroni check is tautological rather than an independent null-family false-positive verification. One combined positive-control/selection-test integrity item; do not double-count QC-020's earlier lookahead/cost root cause. Require planted underlying directional return then signed payoff (or already-signed positive payoff once), mirrored long/short tests and independent null-family calibration; report actual executed tests and no invented acceptance. OPEN; source draft reviewed, not run, no market claim. Counters: Dot2, DeepSeek2, Gemini6, Google3, internal coding8, Qwen4, Z.ai1, Mistral0 and Leo0 recorded (not assertions of full audit).
