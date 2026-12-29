# Build index - RAS.Labs MT5 BTC / XAU Research Protocol

Canonical index (30 Dec 2026 07:46 AEDT). Separate branches remain unmerged; reference exact commits, not assumed integration. Research-only, no actual Strategy Tester run yet; no market edge verified. One dedicated account/terminal/EA instance in any later owner-enabled demo; no demo needed now.

| Component | Verified branch / commit | Entry point and evidence | Gate still open |
|---|---|---|---|
| Native MQL5 engine | [dev/dot-e003](https://github.com/RASAidan/MT5---EA/tree/dev/dot-e003) `0de135c` | `src/E003SessionImpulse.mq5`, `src/include/*`, `tests/E003_QA_AUDIT.md`; 24 synthetic fixtures, compile 0/0 (builder); E003 rejected | Real/native tester and broker parity; actual state identity |
| Statistical evaluator | [research/dot-quant-audit](https://github.com/RASAidan/MT5---EA/tree/research/dot-quant-audit) `4784578` | `research/quant_audit/evaluator.py`, README, 10 fixture tests; all-scheduled net bps and missingness | Selection-adjusted inference and distinct-time controls |
| Ownership / quarantine | [research/dot-ownership-quarantine](https://github.com/RASAidan/MT5---EA/tree/research/dot-ownership-quarantine) `a3bbf11` | `research/ownership_audit/model.py`, HANDOUT; 10 fixtures | Actual broker identity and cross-terminal exclusivity not proven |
| UTC clock/session | [research/dot-clock-safety](https://github.com/RASAidan/MT5---EA/tree/research/dot-clock-safety) `7ef3f4b` | `research/clock_audit/fixture.py`, HANDOUT; 14 fixtures | Broker UTC offset and session rules unverified |
| Synthetic tester feed | [research/dot-synthetic-smoke](https://github.com/RASAidan/MT5---EA/tree/research/dot-synthetic-smoke) `40d3d2f` | `research/synthetic_smoke/fixture.py`, HANDOUT; 10 tests, both full generated CSVs validated, 529,860 rows each (source only in repo) | Isolated MT5 import, symbol creation, tester execution and receipt validation |
| Contract spec gate | [research/dot-contract-spec](https://github.com/RASAidan/MT5---EA/tree/research/dot-contract-spec) `c48e0a7` | `research/broker_contract_validator.py`, `docs/BROKER_CONTRACT_GATE.md`; 39 pass incl 15 new fixtures | Actual dated XM broker contract/quotes/costs; hash not authenticity |
| Selection-adjusted inference | [research/dot-maxt-selection](https://github.com/RASAidan/MT5---EA/tree/research/dot-maxt-selection) `0c05dd3` | `research/selection_audit/max_t.py`, example, HANDOUT; 21 tests incl 11 new; common-calendar one-sided maxT synthetic A naive +.0830 to adjusted -.0995bp | Market calibration, actual cost and valid dependence/independence remain unverified |
| M15 BTC E007 ingress QA | [research/dot-e007-ingress](https://github.com/RASAidan/MT5---EA/tree/research/dot-e007-ingress) `58c9aee` | `research/e007_ingress/fixture.py`, example, HANDOUT; 16 new synthetic tests, deterministic M15 cutoff/unknown handling | Real feed coverage, market/broker quote parity and net edge remain blocked; proposal only |
| Synthetic smoke correction | [research/dot-smoke-audit-fix](https://github.com/RASAidan/MT5---EA/tree/research/dot-smoke-audit-fix) `16510ec` | 16 tests incl 6 new; strict type/duplicate metadata and qualifying long/short, gap and spread QA profiles up to sizing gate | New full profile generation and isolated MT5 import/execution not yet verified |
| Infra proposal | Astra a0947b8 reported | six fixtures reported; artifact transfer not independently verified | 401 transfer; optional until review |

Run `python -m unittest discover -s tests -v` in each independent checkout; contract suite includes the original 24, so distinct checks = 24+10+10+14+10+15+11+16+6 = 116. Actual native strategy execution not validated by Python tests. Do not merge until lead/owner review. No heavy or credentialed terminal execution. All public source and exact commit context bundled at [reviewer_snapshot.txt](reviewer_snapshot.txt) (frozen source 0de135c and docs 0389a69; newest branch findings in this index and handout).

## Data and flow
1. Immutable source manifest/canonical event time plus receive time, exact requested symbol, verified data coverage and cost contract.
2. Broker quote normalization, actual tick units/volume and session; preserve missing data, never fill gaps with synthetic bars for parity.
3. Independent strategy module emits logged scheduled opportunity; no future observations. M15 scalp and slower signals separately governed. No grid or martingale.
4. Guard validates account/session/risk, unresolved broker state and contract; tester only for current phase. Decision/skip reason recorded.
5. Execution/ledger reconciles actual deal IDs, partials, fee/swap/profit, initial risk and closure, quarantine unknown state. The native code and synthetic audit models are separate until verified integration.
6. Offline evaluator evaluates net all-scheduled bps/cash, matching controls, uncertainty, multiple testing and cost stress. A strategy not meeting gates cannot enter product. Produce versioned reproducible evidence and user-facing dashboard with no result claims from synthetic runs.

## Next milestones
- Independent review of the new fixture code/metadata, freeze synthetic import settings and credential-free isolation; verify no FILE_COMMON/external network, one local agent. Schedule an actual isolated smoke only when environment can prove isolation. Generated ticks are smoke only.
- Actual broker specification and tick parity blocked; no demo login now, no connected full-history download and no 2024-26 access. Do not reuse prior holdout as fresh confirmation.
- M15 BTC proposal L1S-C, independent gold candidate pending. E005 owner parked, E001/E003 rejected. Slow carry tail-risk candidate low priority (sample requirements many years). See EXPERIMENTS.
- Each checkpoint: review and record evidence, red-team another department and Dot, explicitly state test/failure and branch; no fabricated sign-offs. Conserve scarce reviewers; Claude paused until owner resumes. Free reviewers receive exact source packet, no need to duplicate existing evidence.

Reviewer and contributor quality: [QC register and mistake counters](QC_REGISTER.md).
