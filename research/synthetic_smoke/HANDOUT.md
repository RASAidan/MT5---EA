# Synthetic custom-symbol smoke fixtures (offline, review only)

No MetaTrader startup, installation, account, broker history, real market rows, real ticks or sealed dates. E003 remains rejected/inconclusive; E005 remains owner-parked. The synthetic smoke can eventually exercise code paths in an isolated Strategy Tester but cannot evaluate a market edge, actual fills, broker cost or profitability.

## Exact commands

    python -m unittest discover -s tests -v
    python -m research.synthetic_smoke.fixture generate --symbol BTC_SYNTH_QA_ONLY --year 2022 --output artifacts/btc-qa-2022
    python -m research.synthetic_smoke.fixture generate --symbol XAU_SYNTH_QA_ONLY --year 2023 --output artifacts/xau-qa-2023
    python -m research.synthetic_smoke.fixture validate --directory artifacts/btc-qa-2022

Use a new output directory; generation refuses an existing directory instead of replacing files. Validation is streaming with standard library, including a SHA256 checksum and comparison against the exact integer-generated rows. Templates are emitted only after full validation. Unknown names, real symbol names, other years, changed metadata, noncanonical data, missing or rehashed truncated rows and undeclared gaps fail closed. The validator checks CSV and manifest; never treat a manually modified config as verified. Generated CSV, manifests and templates live under ignored artifacts/; do not commit generated history.

### Fixture contract

Only BTC_SYNTH_QA_ONLY and XAU_SYNTH_QA_ONLY, synthetic M1 bid-bar data. Their digits, price tick and point are 2 / 0.01 / 0.01, with 10 and 3 spread points respectively (0.10 and 0.03 price-unit spread). Prices are integer-tick deterministic patterns, not sourced or fitted from market data. Synthetic contract units are 1 and 100 per lot, USD margin/profit currencies, 0.01 minimum/step, synthetic CFD assumptions. These are not XM specifications. Tick volume is positive synthetic count; real volume is explicitly zero. Quote/trade calendar is a hypothetical 24/7 schedule for both, not BTC or gold market hours.

CSV header: date,time,open,high,low,close,tickvol,volume,spread. Comma separator, one header row, YYYY.MM.DD HH:MM, UTC synthetic timestamp interpreted as server offset 0; no DST. Exact OHLC ordering, positivity and point precision are checked. Time ordering and canonical deterministic comparison enforce exact row range and the sole declared gap. Dates are restricted to 2022 or 2023 smoke, with entire preceding calendar year of 1-minute warmup (2021 or 2022). Smoke begins Jan 1 00:00 UTC, ends Jan 4 00:00 exclusive; deliberate synthetic gap Jan 2 14:00–15:00 UTC tests no backfill. Each fixture has 529,860 rows (525,600 warmup minutes + 4,320 smoke minutes - 60 gap minutes). No sealed years are used. Tester import may interpret dates differently: verify imported timestamps/range and custom symbol specification independently.

## Inert tester template and review gates

Official MetaQuotes documents custom symbol M1 import fields and ability to test custom symbols, and describes tester history preparation including previous-year buffer. See [custom financial instruments](https://www.metatrader5.com/en/terminal/help/trading_advanced/custom_instruments), [historical data preparation](https://www.metatrader5.com/en/terminal/help/algotrading/test_preparation), [tester configuration](https://www.metatrader5.com/en/terminal/help/start_advanced/start), and [generated ticks](https://www.metatrader5.com/en/terminal/help/algotrading/tick_generation). Use only generated ticks (Model=0) to smoke the fixture, never interpret them as actual broker ticks.

The emitted tester.ini.template is **not runnable as supplied**: expert, input set and unique local report are mandatory reviewed placeholders. No start/launch command or account login is provided. Use only an independently approved, credential-free portable isolated profile with network disabled; do not open a connected or active terminal, import into the active profile, download or synchronize broker history, or use real symbols. In approved future isolated setup, create only the exact custom symbol and manually verify all specification fields, quote/trade sessions, import separator and 1 header skip; confirm imported UTC range and local-only report destination before any test. Explicitly set tester-only demo forward false and offset 0. The template disables live trading and DLL imports, remote/cloud agents and optimization. UseLocal=1 enables local agents, not an exact worker-count setting; manually disable all but ONE local agent and verify isolation. A single non-optimization run is requested. No launch was performed. No test result, trade receipt or EA runtime success is established.

## Native harness static audit

In dev/dot-e003 public source, Git search for FileOpen/FILE_COMMON shows only src/E003SessionImpulse.mq5 local file open flags FILE_WRITE, FILE_CSV, FILE_ANSI, FILE_SHARE_READ, not FILE_COMMON. No FILE_COMMON references found in scanned main or native source/test tree. No separate native harness source found in those refs; its runtime file routing, local tester-agent Files path, CSV import and extraction of exact receipts remain blockers. Do not assume terminal common folder or active user Files path. Source scan only; no active terminal inspected.

## Offline evidence

Ten stdlib unit tests cover allowlist, previous-year range, exact row count, OHLC/tick/volume/spread, malformed timestamps/schema, hidden gaps/duplicates/truncation, manifest/checksum tampering, recomputed checksum on truncated data, existing directory refusal, and inert configuration generation only after validation. Both full CLI generation commands above completed and revalidated every row: BTC 2022 = 529,860 rows, 29,961,226 bytes, SHA256 5fe700b87ef48bdd493d47ac436c84c8b3619111226db49c996c2dbe19bef3c1; XAU 2023 = 529,860 rows, 27,311,926 bytes, SHA256 c5ca2af4b60edebc180774bc2bf57ddad6e15dacd16cec5dcb140873aa65e022. These are synthetic CSV checksums, not market-data fingerprints. Any claimed broker tester run must provide separate genuine logs, symbol specs, imported data verification, tester report and ledger reconciliation; this project merely generates synthetic input.
