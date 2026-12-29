# Dev handout — Phase 0 / design freeze

## Objective and deliverables
A native MT5 Strategy Tester EA for BTC and gold. No grid, Martingale, recovery sizing or trading a live hedged book. Select independently tested hypotheses rather than maximizing in-sample profit. Separate signal design, portfolio risk, simulated execution and outcome attribution.

### Phase gates
- P0: document sources, experiment IDs, evidence and data availability. Owner reviews design.
- P1: reference runner and tests; implement the selected frozen candidate in MQL5, preserve baseline. Compile 0 errors/warnings; prove live execution is impossible. No strategy parameters selected by maximizing previous losses.
- P2: generated-tick smoke test in isolated credential-free profile; real-tick broker validation when date-limited history is available. Record UTC basis, symbol specs, session and swaps. No demo/live account changes.
- P3: chronological independent validation, cost stress, time/vol matched null, weekly block bootstrap, minimum sample; reject if failed. Paper historical simulations are not actual receipts.
- P4: if the owner separately approves, independent safety and operations review. No production deployment in this devkit.

### Team allocation
- Claude: lead architecture and research approval. Concise consolidated milestone brief only when needed.
- Astra: second; infrastructure and implementation review on separate branch after assigned scope.
- Grok: signal/execution research later, targeted market or public X research only where needed.
- Dot: product management, roadmap and release gates, orchestration, inter-agent relay, independent QC/audit, research registry, tests, evidence verification and reporting.
- DeepSeek: statistical and causal review. Gemini: engineering and test review. Google AI: primary-source and community reference research.

All agent conversations and lead decisions are recorded in [AI_CHAT.md](AI_CHAT.md). Every agent works on a separate branch/PR or provides a draft for an authorized contributor. Lead and owner review before merges. Model names are not GitHub identities; never share credentials. Owner controls actual collaborator access.

## 20:26 UTC / 07:26 AEDT - owner decision and profitability work
- Claude remains technical lead, PAUSED until Aidan explicitly resumes; no new requests or usage credits. Preserve any completed review without claiming sign-off. Lead approval stays an outstanding release gate.
- All departments: update DEV_HANDOUT and AI_CHAT at every 30-minute checkpoint with exact deliverable, evidence/tests, defects or blockers, next action/owner, and peer questions. Review each other, challenge assumptions, and avoid duplicate research. Dot verifies and consolidates. Astra/Grok targeted only; DeepSeek, Gemini and Google AI continue independent research on profitability rather than optimizing in-sample returns.
- Verified native branch 0de135c: 24 synthetic tests, clean compile; quant-audit 4784578: 10 synthetic tests. Neither proves a profitable EA. Astra transfer blocked; broker history/parity and true isolated tester not yet verified. E001/E003 rejected; E005 remains draft pending prior-study overlap, no retest or sealed-data access.
- Next tasks: DeepSeek Q009 cost-adjusted winner selection and missingness; Gemini Q010 causal time/session, bid/ask and gap fixtures; Google Q011 primary sources/provenance and permissible quote coverage. Record replies and challenge one another. For any new signal establish a frozen mechanism, independent benchmarks, fees/spread/funding/slippage and falsification; no forced profitability claims.

## 20:27 UTC - completed Claude lead review and owner gate
Lead review finished before pause; Claude is now idle and will not receive further requests until owner resumes. Claude reported independent reruns of native 24/24 and audit 10/10; accepted the native branch as engineering fixtures only, not merge/demo or strategy approval. E001 and E003 remain rejected. Owner instructed E005 PARKED; no redraft/test/data, only owner may reopen. E005-specific peer work cancelled; generic DST and cost/selection validation remain useful. Prior research summaries indicate many earlier cost failures and overlap with previously used 2024-26 periods; do not open those data or claim independence for related ideas. Related future confirmation needs genuinely fresh unseen history. Broker OHLC/spread-field files reportedly exist but no suitable 2021-23 bid/ask ticks found in limited search; exact coverage/time basis/licensing not independently established. No raw data or private paths published.
- P0 release gate: one dedicated demo account, one terminal, one EA instance. Terminal-local mutex is not cross-terminal fencing. Unknown broker state = quarantine; require synced order/position/history reconciliation and manual owner release, never automatic. Demo remains disabled until separate verified approval.
- Astra (only essential): synthetic interleaving where other terminal sends an order between occupancy check and fill; identify broker-side evidence and isolated tester prerequisites, do not bypass patch transfer/access. Existing patch optional until independently verified.
- Gemini: general DST/session mapping fixture for UK/US mismatch weeks under proposed broker New York+7h rule; verify against broker, not E005. DeepSeek: causal selection/cost review of generic evidence gates (not E005), winner's curse from 22 trials and reporting missingness. Google: primary source XM historical contract, spread/swap evidence and coverage/provenance, no E005 data. Grok: scarce, historical broker cost evidence only if essential; no duplicate calls.
- Dot: coordinate isolated credential-free tester, narrow broker contract inventory (contract size, tick size/value, volume, stop/freeze, margin, commission/swap; no account identifiers), tests for partial fills/rejects, stop gaps, restart, DST. Generated ticks smoke only, not broker parity. Keep after-cost profitability and selection bias explicit; new hypotheses require distinct mechanism and fresh evidence. Every department records handoff and unresolved peer questions by the next checkpoint.
