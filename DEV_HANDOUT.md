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
- Dot: research registry, independent model checks, test result audit, consolidation and change control.
- DeepSeek: identify look-ahead, matching bias, multiple testing, solve quantitative tests. Supply concise reproducible specifications / PR if access exists.
- Gemini: modular architecture and tester edge-case design; write test matrices, not live execution.
- Google AI: find primary academic and project documentation; verify implementation assumptions and licensing.
- Grok (scarce usage): targeted public X/market research with source/timestamp and independent critique only where necessary. No social signal earns risk.
- Astra (scarce usage): one consolidated implementation handoff after design freeze. Preserve working baseline, test-only guards, and diagnose compile/test issues.

Each agent works on a separate branch/PR or provides a draft for an authorized contributor. Model names are not GitHub identities; never share credentials. Owner controls actual collaborator access.
