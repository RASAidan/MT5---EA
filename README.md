# RAS.Labs — MT5 EA research devkit

**Status: planning/research only. No live trading or deployment. No proven edge.**

Goal: develop a reproducible, cost-aware Expert Advisor for XM MetaTrader 5, evaluating BTCUSD and XAUUSD/GOLD separately. A strategy must earn its allocation; positive simulated returns alone are insufficient.

Start with [AGENTS.md](AGENTS.md), [Dev handout](DEV_HANDOUT.md), [Architecture](docs/ARCHITECTURE.md), [Test protocol](docs/TEST_PROTOCOL.md), [Experiment registry](research/EXPERIMENTS.md), and [Primary/community references](research/SOURCES.md). Coordinate through [Dev chat](DEV_CHAT.md) and pull requests.

The existing local research EA is a separate, tester-only baseline. The E003 native research prototype is now in src/. See [E003 native documentation](docs/E003_NATIVE.md) for frozen rules, test limitations, opt-in hedging-demo guard and proxy rejection/inconclusive evidence. No real order execution, account files, secrets, raw journal or broker history are included.
