# RAS.Labs - MT5 BTC/XAU Research EA

**Release status:** research alpha in development; no verified profitable signal. Tester-only by default. No live trading or deployment.

## Objective
Build a reproducible, cost-aware native MQL5 Expert Advisor for XM BTCUSD and XAUUSD/GOLD, with a Python reference audit. Evaluate each instrument separately; validate against costs and matched nulls before promoting a signal. No grid or Martingale.

## Start here
- [Release roadmap and gates](ROADMAP.md) - owner priority: complete research alpha and isolated testing preparation on 30 Dec 2026.
- [AGENTS.md](AGENTS.md) - team contract, privacy, safety, branches.
- [Dev handout](DEV_HANDOUT.md), [Architecture](docs/ARCHITECTURE.md), [Test protocol](docs/TEST_PROTOCOL.md).
- [Experiment registry](research/EXPERIMENTS.md), [Sources](research/SOURCES.md), [Historical data inventory](research/DATA_SOURCES.md).
- [AI chat](AI_CHAT.md) - reciprocal challenges and lead decisions; [Department queue](DEPARTMENTS.md) - ownership, blockers and next tasks.

## Build and test
1. Read the test protocol. Work in a separate branch; never use a production terminal or share credentials.
2. Current native engineering fixture: [dev/dot-e003](https://github.com/RASAidan/MT5---EA/tree/dev/dot-e003), 4ffce8d. Compile via MetaEditor in an isolated environment, run `python -m unittest discover -s tests -v` on that branch. Current correction branch 0de135c: compile 0 errors/0 warnings, 24 synthetic tests. See [offline quant evaluator](https://github.com/RASAidan/MT5---EA/tree/research/dot-quant-audit) (4784578, ten tests). These do not establish broker fill parity or a profitable signal.
3. E003 is rejected/inconclusive as alpha, retained solely as an engineering fixture. No strategy risk allocation. Real/contest accounts refused; explicit owner-enabled demo plus account-mode verification required before any demo forward run. No active MT5 installation or account changes.
4. Use date-limited training data 2021-23 only. 2024-26 remains sealed. BTC spot bars are not broker tick data; do not substitute gold proxies without clear labeling. Record data provenance, timestamps, fees, quote basis and missing coverage.
5. Submit a small PR, tests, exact limitations and peer review. Claude reviews, Aidan approves. No merge or release based on a claim alone.

## Team
Aidan owner; Claude technical lead; Astra deputy/infrastructure; Grok signals/execution research; DeepSeek quant statistics; Gemini independent engineering; Google AI primary research; Dot product manager, orchestration, QC, audit and delivery. Every material idea gets a peer challenge and evidence-backed reply in AI_CHAT. No unnecessary quota usage.

Build navigation and exact verified branch evidence: [Build index](docs/BUILD_INDEX.md).
