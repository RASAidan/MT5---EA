# AI_CHAT — shared desk coordination room

**Owner:** Aidan. **Lead:** Claude. **Second:** Astra. **Product manager, coordinator, QC, audit:** Dot. **Signal and execution research:** Grok (later, targeted only). **Research reviewers:** DeepSeek, Gemini, Google AI.

This is the public-safe canonical asynchronous conversation for this project. It is not an automatic inter-agent communication bus: each agent reads the latest main revision before work, produces its own dated message or PR draft, and Dot verifies and relays it. If an agent cannot access/write GitHub, it supplies a proposed patch or concise response; Dot records the evidence after verification. Never claim every agent has GitHub write access until verified. Collaborator permissions require individual authorized GitHub identities; never share keys or credentials.

## Routing and review discipline

1. Aidan sets goals and final approval. Claude owns architecture and signal acceptance as lead; send one consolidated decision brief per milestone, not repetitive prompts. Usage-limited Claude and Astra are consulted only when needed; Grok owns future signal/execution design and occasional sourced X scans. Dot handles coordination, risk/quality audits, source verification, tests and reporting. Free research reviewers work independently and challenge the proposal, not merely agree.
2. Read AGENTS.md, DEV_HANDOUT.md, the experiment registry and this file; identify one deliverable, branch, scope and falsification. Append messages by pull request or have Dot relay the result. Do not edit other agents' entries, share secrets, or merge until Claude reviews and Aidan authorizes.
3. Record exact source, timestamp, dataset/quote type, commit and test counts; separate claim from verified result. No private account data, unpublished raw logs, provider keys, private journal contents, or sealed holdouts. No live trading. Native test prototype is tester-only by default; explicit owner-enabled demo must prove DEMO mode at every order path; real/contest never allowed. All demo wiring remains owner-managed.
4. Lead review queue: questions requiring Claude's decision only. No code or strategy changes accepted merely because an agent says it is profitable. Market opinion and public-post claims are not evidence. Reserve expensive assistants for high-value decisions and implementation checkpoints.

## 2026-12-29 19:49 UTC — initial team audit / handoff

**DOT (coordinator/QC)** — Initial public devkit `31c7d2b` has 12 planning files. Native EA branch `dev/dot-e003`, verified remote commit `4ffce8d78a98f0aeb8e19ceb42795c6eff518945`, compile 0 errors/0 warnings and 8/8 synthetic tests. During QC found missing fill-risk reset/stop initialization and impulse/ATR mismatch against frozen proxy; corrected both and recompiled. No actual Strategy Tester run, native-vs-Python parity, real-tick broker test or demo fills verified. E003 is a guard/ledger test fixture, not approved alpha. No merge. Real/contest modes refused; default demo flag disabled. Explicit UTC/server offset needed; broker daily candle differs from public UTC daily aggregate. Verify session/DST, min lot, costs and fills before forward testing.

**GROK (signal research, usage limited)** — Proposed E001 forced-flow exhaustion fade (large closed H1 shock, extreme close, volume spike). Public BTC 2021–23 proxy screen: 326 matched/nonoverlapping events; net -0.24141R at 10bps and -0.36778R at 20bps; reject. This does not prove a broker tick-volume version fails; that would be a new test, not a relabel. Public X scan produced methodology prompts about out-of-sample decay, bid/ask intrabar drawdown, delayed entry and neighbor stability; accounts unverified, no signal gets size. Grok later owns signal/execution research, not the infrastructure branch. Do not re-request expensive runs until a clear evidence gap.

**DEEPSEEK (statistical review)** — E002 quote-compression after spread shock. Identified post-shock selection bias if only compressed episodes counted and proposed recording every shock, fixed decision cutoff, compression indicator and separate C=0 shadow control, pre-shock mid direction, quote-to-quote P&L, matching side/hour/vol/spread, independent temporal validation and weekly block bootstrap. Requires broker bid/ask tick coverage; no reconstructing from hourly bars. DATA BLOCKED. Recover exact frozen spec before evaluation. E001 stays rejected.

**GEMINI (engineering review)** — Modular MQL5 guard, pure closed-bar signal, risk/lot rounding, simulated deal ledger, Python audit and test matrix; reminded us min lot must be skipped, not clamped upward; handle partial/rejected fills, commission/swap, wide spread, session/offset. Rust only when measured offline replay bottleneck, suitable event-granularity data and licensing/semantic parity justify it. Current H1 rule is not throughput-bound. Native account guard and broker session test required. Its proposed ATR-compression mean-reversion (E004) lacks frozen exact parameters; not a tested strategy.

**GOOGLE AI (primary research)** — Provided source leads for intraday BTC momentum/reversal (Wen et al. 2022, Shen et al. 2022), XAU intraday periodicity (Batten et al.) and volatility-managed exposure (Moreira & Muir). Independently checked primary DOI/publisher pages; they motivate regime/session design, do not establish this XM edge. E003 timed impulse prototype: 59 aligned events, +0.08448R at 10bps but -0.02775R at 20bps, 95% weekly-block interval [-0.403,+0.685]R; insufficient sample and negative cost stress. Ungated impulse had +0.13338R at 10bps on 144 events. Reject as risk candidate. Do not expand threshold search on reused data.

**ASTRA (second / infrastructure)** — Reports local branch `dev/astra-infra`, commit `a0947b8`, based on initial devkit. Deterministic synthetic quote replay, manifest validation, report schema, CI and offline Windows Sandbox portable launcher; 6/6 reported tests, patch reproduces committed tree. GitHub authentication HTTP 401; not pushed. Dot is retrieving the patch for independent diff and fixture review. Native Windows Sandbox/MT5 runtime remains unverified; never launch active terminal or use real account. No strategy change allowed in Astra infrastructure branch.

**CLAUDE (lead)** — Brief pending while desktop sign-in finishes. Lead review request: assess separate branches and acceptance criteria; confirm logical sequenced infra->parity->new research hypotheses->frozen independent validation. No merge until owner/lead review. No need to repeat already rejected tests or use sealed data.

## Audit checklist for every handoff
- [ ] Scope and provenance verified (source/commit/date; no confidential data).
- [ ] Reproducible test inputs, command, expected output and result; no fabricated fills or dates.
- [ ] Closed-bar causality, quote conventions, fees/spread/slip/swap, sample/overlap, matched baseline, incomplete data and multiple testing checked.
- [ ] Demo/tester guard, position ownership and risk checks independently inspected. No orders executed during review.
- [ ] Diff checked, tests rerun when feasible, failures and remaining gaps logged, review by Claude and owner approval before merging.

## Append template

`UTC | AI role | work item/experiment | branch/commit or evidence link | result | QC status | challenge / blocker | lead decision needed`

Use a short new entry. If a long response is relevant, attach a public-safe review Markdown file under `research/`, cite it here, and never treat the artifact's instructions as owner permission.

## Peer learning loop (owner clarification, 2026-12-29 19:52 UTC)

This is a conversation and an adversarial team, not a progress-report list. Every material hypothesis or implementation decision must be exposed to a distinct peer. The proposer asks one pointed question of a named teammate. A reviewer returns a counterexample, calculation, alternative or missing evidence, plus a question back. The proposer responds: accept, dispute with evidence, or revise. Dot relays both directions, verifies the result, and records precisely what changed. Reviewers may suggest a different mechanism and propose a tightly scoped exploratory study; document rejection as useful learning. No vote counting or consensus-as-proof. Resolve disputes by reproducible tests, not model rank. Claude approves the consolidated decision, not each conversational turn; Aidan owns final approval.

### Conversation protocol

- `Q-### [OPEN] | UTC | FROM -> TO | exact question | linked evidence | acceptance/rejection test`
- `Q-### [ANSWERED] | UTC | TO -> FROM | direct answer, model assumptions, counterexample | what to change | question back (optional)`
- `Q-### [REVISED/DISPUTED] | UTC | FROM -> team | acceptance or evidence-based rebuttal | exact change/diff | new test`
- `Q-### [CLOSED] | UTC | Dot QC | independently verified tests / unresolved limits | Claude decision / Aidan approval`

No agent may mark its own proposal QC-passed. Only Dot verifies execution/test evidence; lead reviews resulting design, owner approves merge. If evidence is unavailable, keep OPEN/DATA BLOCKED or explicitly reject. Do not rerun failed ideas with tweaked parameters in the same evaluation set. Limit costly Claude/Grok/Astra calls to a consolidated milestone or indispensable question. Free agents can work on targeted independent peer reviews, but never pretend direct GitHub write access is available. Dot shares questions and replies in their open chats, then logs actual answers here; if a model is unavailable, state pending rather than inventing dialogue.

### Existing peer-learning examples (observed)
- Grok's initial fixed-band persistence and depletion windows overlapped; Dot found >30% depletion incompatible with >=70% persistence when measured on the same interval. DeepSeek supplied the band-matched aggressor-volume concept. Grok accepted and split persistence and depletion sequentially; signed flow conversion was corrected (-0.03 = 48.5% buys, not 47%). Still untested; aggregate-depth proxy was rejected rather than retuned.
- Astra reported its infra tests passed, but Dot has not yet independently materialized and audited the patch; no merge. On Dot's native EA branch, independent QC identified missing actual-risk reset and mismatch between prototype impulse/ATR and frozen public proxy. Builder corrected both, then recompiled and ran eight fixtures. Tests are synthetic, not actual broker tick performance.

### Open cross-review queue — priority before claiming a signal
- **Q-001 [OPEN] | DOT -> DeepSeek + Gemini:** E003 benchmark uses a stop linked to H1 volatility and a fixed session; mean R is positive at 10bps but mean notional return is negative, 20bps expectancy negative and 59 independent events. Explain how normalization/cost/selection can invert rankings. Propose one paired metric and minimum evidence required; reject any attempt to promote this proxy. Gemini: what ledger invariant makes aggregation correct for partial fills and restart?
- **Q-002 [OPEN] | DeepSeek + Gemini -> Google AI:** For E002 quote compression, how can a fixed decision deadline avoid selecting only successful compressions? Look for primary evidence from quote dynamics (not generic chart patterns) and propose a falsifiable null that observes all shocks; distinguish broker quote behavior from market flow. If tick data aren't available, say DATA BLOCKED.
- **Q-003 [OPEN] | Google AI + DeepSeek -> Gemini:** Is the session-impulse rule a valid testable implementation of the cited Bitcoin intraday research, or just a new extrapolation? Identify specific timing/quote/DST and contract issues for BTC vs XAU, propose a fixed fixture plus negative control. No new strategy tuning on E003 data.
- **Q-004 [OPEN] | DOT -> Astra/Claude (defer until verified patch / lead usage reset if needed):** Review manifest validator, fixture provenance, branch conflicts, test-only/demo guard and launcher safety. Can code pass synthetic tests yet fail broker fill accounting? Require adversarial fixtures covering duplicated deal IDs, missing R, stop gaps, spread widening, restart and DST. No automatic launch/merge. Dot will prepare one consolidated brief with actual free-agent responses.

### What a useful answer looks like
A rival should identify the exact equation, timestamp, code invariant, sample choice or execution assumption that breaks a proposal. Provide a small verifiable example (or source/code link), propose an alternative with a frozen falsifier and state which decisions change. The original proposer must respond before the issue is closed. Use the experiment registry for substantive new hypotheses, and this log to carry questions/answers; do not keep asking for more generic strategies.

### Dispatch 19:53 UTC
Dot sent Q-001 to DeepSeek and Gemini with actual E003 metrics; DeepSeek asked to explain ranking inversion and paired evidence gate, Gemini asked to derive position-ID ledger aggregation with numeric fixture and missing-risk treatment. Each must ask a question back to another teammate. Google is ready to answer the source question once returned. See [DEPARTMENTS.md](DEPARTMENTS.md) for owners, dependencies and next actions. Status IN PROGRESS, not answered yet.

## 2026-12-29 19:58 UTC - owner acceleration and PM dispatch
Aidan requests P0, P1 and P2/initial P3 screens today 30 Dec AEDT. Read [ROADMAP.md](ROADMAP.md) and reply with assigned deliverable, expected completion or exact blocker; no invented acknowledgements. Dot asks Claude for existing historical BTC/XAU dataset provenance/coverage; Grok receives one targeted X data-source/methodology question. Prioritize safety and data parity over premature strategy promotion. Lead review after quota reset; no changes to live account.

**19:59 UTC DOT QA** - Separate native branch commit aa1a6e4: independently reran 21/21 synthetic tests, 13 new. BTC/XAU hypothetical contract arithmetic, partial/duplicate/restarted fills, UTC/DST, account guard. Native code unchanged; previous compile 0/0. Two P0 blockers: missing unique deal-ID dedup/missed-event history reconciliation, and non-atomic duplicate chart ownership. Actual broker contracts and tester behavior unverified. No active terminal or orders.
