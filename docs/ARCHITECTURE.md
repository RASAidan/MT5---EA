# Architecture decision record: MQL5 + Python, optional Rust

## MQL5 native runtime
Broker symbol/session/margin rules, tick events and order accounting live in MetaTrader. Native .mq5 -> .ex5 runs under Strategy Tester. No live adapter in this phase. Keep pure signal/risk functions deterministic and separate from tester execution. Use CopyRates/CopyBuffer with completed bars, SymbolInfoTick for bid/ask, SymbolInfo* for dynamic specifications, OrderCalcProfit/Margin, OrderCheck, and OnTradeTransaction for simulated fills. The implemented E003 prototype defaults to MQL_TESTER; explicitly enabled hedging demo is the only permitted forward account mode. OnInit and every order path assert the guard; real/contest accounts are rejected. Use distinct strategy magic and isolated tester profile. No DLLs or external network dependency.

Modular design (see E003_NATIVE.md for current implementation; fuller ledger/launcher and evaluation remain proposed):
- `src/EAResearch.mq5`: orchestration, guard, state machine.
- `src/include/Signal.mqh`: frozen signal; no order calls.
- `Risk.mqh`: tick-value-aware sizing rounded down to broker step; skip below min lot; account for fees, slip, margin and exposure.
- `TesterLedger.mqh`: reconcile deal ID, requested/filled volume, price, commission, swap, reason, timing.
- `Session.mqh`: server timezone, sessions/rollover/weekends. No new order when unavailable; forced-time-exit cost model.
- `tests/`: pure deterministic fixtures; duplicate ticks, gaps, stop/target ambiguity, invalid specs, lot rounding, stale quotes and rejected simulated orders.
- `research/`: Python reference backtest, data manifest and rolling evaluation.

## Why not Rust for the EA?
Rust is strong for deterministic, parallel high-throughput replay, structured data and state machines. But MT5 runs native MQL5 EAs; a Rust DLL/bridge adds state synchronization, OS and security/runtime dependencies and does not make broker execution more accurate. H1/15m rules are not compute-bound. Use Python/pandas for exploratory research and test parity. Profile before introducing an independent offline Rust engine; if justified, use typed event schemas, deterministic snapshots and parity tests with Python and MQL5. An external engine cannot substitute for Strategy Tester real ticks.

## Event ledger schema
`experiment_id, symbol, signal_utc, entry_utc, exit_utc, signal_side, entry_bid, entry_ask, expected_entry, actual_entry, exit_bid, exit_ask, actual_exit, requested_lots, filled_lots, initial_risk_usd, spread, commission, swap, slippage, reason, retcode, pnl_usd, pnl_R, data_quality, build_hash`.

No account identifiers or keys in exported public artifacts. Record missing values as missing, never zero by assumption.
