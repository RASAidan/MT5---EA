# Release roadmap - 30 Dec 2026 (AEDT)

Owner priority updated 06:58 AEDT: compress research alpha and isolated tester/initial screens into today. These are target checkpoints, not completed results. Technical lead review is a release gate; missing data or tooling is an explicit blocker, not grounds for pretending success. No production deployment or live orders.

| Target AEDT | Milestone / owner | Acceptance / evidence |
|---|---|---|
| 07:30 | P0 shared README, roadmap, dev handoff / Dot | Canonical docs and branch status verified; actual lead brief and reviewer replies tracked separately |
| 10:30 | P1 v0.1 research alpha candidate / Dot + Astra; Gemini review | Native BTC/XAU harness compiles clean; contract, risk, guard, accounting, partial/rejected fill and timing fixtures; Astra patch audited before integration; no live adapter |
| 14:00 | P2 isolated tester & data inventory / Astra + Dot | Portable credential-free environment verified; generated-tick smoke if available; 2021-23 broker tick manifest, coverage, UTC/DST and contract parity. If history unavailable, document blocker and defer real-tick test |
| 18:00 | P3 initial strategy screens / DeepSeek, Google AI, Grok (targeted) + Dot | Frozen rules and matched baselines; separately BTC/XAU; stress fees, delays, spread, slippage; report rejections. No tuning on failed data, no sealed data access |
| 21:00 onward | Lead review / Claude (quota resets), Dot consolidates | One concise review brief, verified branch/test results and open questions; owner reviews remaining risks. No merge unless lead + owner approve |
| 8-14 Jan (conditional) | v0.2 owner-wired demo evaluation | Safety/isolated tester gates pass, explicit demo only, tested feed/contract parity and approved strategy candidate. If no edge, test infrastructure only; do not activate trading. |
| No fixed date | Commercial release | Independent evidence, operational and security review, reproducible after-cost results and owner approval. Requires >=100 independent outcomes over >=26 weeks on appropriately independent data, positive lower confidence bounds and cost stress. Nothing guaranteed. |

## Dependencies and control
- PM: Dot owns priority, scope, acceptance checklist, blockers, reviewer handoffs, verified reports and timeline changes; Claude owns technical design and lead acceptance; Aidan final owner decision. Astra deputies on infrastructure. Grok consulted later for signal/execution only; scarce quotas must be used deliberately.
- Native fixture branch 4ffce8d: compile 0/0 and 8/8 synthetic tests verified; actual tester and broker tick parity not verified. E001 and E003 rejected as signal candidates. Astra a0947b8 reported six synthetic tests but patch transfer/push blocked HTTP401; independent QC pending. Claude desktop app usage was exhausted, resets 21:00 AEDT; request existing data/provenance if available, do not spend on duplication.
- Q-001 statistical and engineering review dispatched to DeepSeek and Gemini; responses pending, Google receives targeted source questions. Each agent reads this roadmap and AI_CHAT before work and acknowledges assigned deliverable or states blocker. A published plan is not an acknowledgement from another agent. Dot updates actual progress, exchanges and evidence only.
- 2021-23 practice only; no 2024-26 holdout access. Never alter live broker settings, positions or orders. Keep machine-specific paths, account details and private data out of public docs. Do not start resource-heavy work on production PC. No false claims of running continuously or profitable results.

## Release checklist
- [ ] P0 documentation and actual handoff acknowledgements
- [ ] P1 clean build and independent synthetic guard/accounting fixtures
- [ ] P2 isolated smoke and broker data parity (blocked if unavailable)
- [ ] P3 frozen independent screens and cost stress, per instrument
- [ ] Claude lead review, Aidan approval

## 20:27 UTC - completed Claude lead review and owner gate
Lead review finished before pause; Claude is now idle and will not receive further requests until owner resumes. Claude reported independent reruns of native 24/24 and audit 10/10; accepted the native branch as engineering fixtures only, not merge/demo or strategy approval. E001 and E003 remain rejected. Owner instructed E005 PARKED; no redraft/test/data, only owner may reopen. E005-specific peer work cancelled; generic DST and cost/selection validation remain useful. Prior research summaries indicate many earlier cost failures and overlap with previously used 2024-26 periods; do not open those data or claim independence for related ideas. Related future confirmation needs genuinely fresh unseen history. Broker OHLC/spread-field files reportedly exist but no suitable 2021-23 bid/ask ticks found in limited search; exact coverage/time basis/licensing not independently established. No raw data or private paths published.
- P0 release gate: one dedicated demo account, one terminal, one EA instance. Terminal-local mutex is not cross-terminal fencing. Unknown broker state = quarantine; require synced order/position/history reconciliation and manual owner release, never automatic. Demo remains disabled until separate verified approval.
- Astra (only essential): synthetic interleaving where other terminal sends an order between occupancy check and fill; identify broker-side evidence and isolated tester prerequisites, do not bypass patch transfer/access. Existing patch optional until independently verified.
- Gemini: general DST/session mapping fixture for UK/US mismatch weeks under proposed broker New York+7h rule; verify against broker, not E005. DeepSeek: causal selection/cost review of generic evidence gates (not E005), winner's curse from 22 trials and reporting missingness. Google: primary source XM historical contract, spread/swap evidence and coverage/provenance, no E005 data. Grok: scarce, historical broker cost evidence only if essential; no duplicate calls.
- Dot: coordinate isolated credential-free tester, narrow broker contract inventory (contract size, tick size/value, volume, stop/freeze, margin, commission/swap; no account identifiers), tests for partial fills/rejects, stop gaps, restart, DST. Generated ticks smoke only, not broker parity. Keep after-cost profitability and selection bias explicit; new hypotheses require distinct mechanism and fresh evidence. Every department records handoff and unresolved peer questions by the next checkpoint.
