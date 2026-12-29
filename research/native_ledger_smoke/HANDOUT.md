# Native/reference ledger smoke harness (non-trading, tester-only)

**Compiled, not run in Strategy Tester.** No MT5 terminal startup, account, broker, real market history, fills or order actions. This is a synthetic code-path fixture for E003, which remains rejected/inconclusive. E005 remains untouched/parked. No profitability or demo-forward approval.

## Files and isolation

- smoke/NativeLedgerSmoke.mq5 is standalone EA source, not the trading EA. It includes ONLY the existing pure src/include/Signal.mqh module and exercises its actual EvaluateE003 against fabricated MqlRates arrays. It does not include Session.mqh because that header also contains account-mode permissions; instead the two pure UTC arithmetic/entry-window expressions are mirrored and statically checked. No order, position, account, symbol history, network or file APIs. OnInit refuses outside MQL_TESTER. OnTick is empty. No inputs, clock inference, real symbol data, execution or management.
- smoke/expected_ledger.txt is the exact independent Python reference output, NOT a native tester receipt. research/native_ledger_smoke/reference.py generates it and compares ledger text strictly, including order, count, header/footer, duplicates, reason fields and values. Input logs are not authenticated by the parser; matching text alone does not establish native provenance.
- A later separately approved isolated credential-free offline tester profile may copy the reviewed standalone EX5 (or source and its relative pure include, preserving directory layout). Never install or run the trading E003 EA for this fixture. Use only synthetic custom-symbol history from reviewed fixture branch, one isolated local agent, no DLL/live/remote/cloud, no active terminal or broker sync. No automated launch command is supplied. Actual Strategy Tester/import is an outstanding gate.

## Exact locally verified commands

    python -m unittest discover -s tests -v
    python -m research.native_ledger_smoke.reference
    python -m research.native_ledger_smoke.reference --compare-log smoke/expected_ledger.txt

31/31 unit tests passed (24 inherited E003 tests + 7 smoke/reference/static tests). Last compare command only checks the reference file against reference logic; it is not native parity.

MetaEditor standalone compile-only used its installed executable with /compile:<absolute standalone smoke source> and /log:<absolute local log> outside active MT5. Result: **0 errors, 0 warnings**, 2640 ms, EX5 14,922 bytes. Binary and compile log remain ignored, not committed. No MT5 terminal/tester launched. Static tests check the tester guard before fixture execution, empty OnTick, actual pure include, fixture IDs and absence of specified trading/network/account APIs in harness and pure include. Static source checks are not an independent runtime sandbox.

## Ledger contract

Prefix RAS_LEDGER_SMOKE|BEGIN|v1; 15 ordered rows; footer RAS_LEDGER_SMOKE|END|15. Row fields: ordinal, synthetic scheduled event ID, integer UTC epoch (NA if offset invalid), status, exact reason, synthetic side (-1/0/+1), impulse milli-price-units, daily ATR milli-price-units (NA when before/failed data-quality evaluation). No live account identifiers. Duplicate event replay remains an explicit row with SKIP/duplicate_event, not silently dropped.

Expected threshold equality (1.000 vs 0.25*4.000) MATCH +1; below threshold .875 SKIP; short equality MATCH -1; trend mismatch SKIP; exact-session gap UNKNOWN missing_session_bars; duplicate H1 timestamp UNKNOWN invalid_h1; unclosed daily UNKNOWN; missing history UNKNOWN; server 16:00 offset +120 => UTC14:00 MATCH; wrong synthetic offset on 17:00 => UTC15:00 SKIP; invalid offset sentinel UNKNOWN; 13:59:59 and 15:00:01 SKIP no backfill; duplicate event ID SKIP; zero daily range UNKNOWN. Exact text in expected_ledger.txt.

## Remaining gate

Only after independent authorization and isolated runtime proof, export the actual single-run tester log (with source/build/fixture identity and isolated profile verification) and run the parser against that log. Any missing, duplicated, reordered, altered or extra ledger lines fail. Runtime native/reference parity is currently **UNVERIFIED**: no genuine tester log exists. Broker server offsets, data availability, actual simulation, signal timing in native OnTick, account/order behavior, execution/slippage, financial results and research edge are outside this harness and remain unverified.
