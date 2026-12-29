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
