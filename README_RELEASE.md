# RAS.Labs local research integration v0.0.1

**Independent source-only candidate; not the Codex b0c8684 200-test delivery.** This local assembly uses 16 pinned remote-verified refs and 76 imported tracked source/doc files. The exact provenance and SHA256 values are in release/source_provenance.json; release/integration_manifest.json pins that manifest and the expected count. No compiled EX5, credentials, private account journals, real data, broker history, or generated market-like CSVs are included.

## Run one command

    python run_offline.py

Python 3.10+ standard library and installed timezone database (zoneinfo Europe/London and America/New_York; Windows may require the tzdata package). The runner verifies the imported source bytes, checks test count and runs the synthetic/fake/static Python tests. No terminals, APIs, accounts, orders or network access are required. No native EA is executed by this command. Expected 204 tests, no skips. This is not a profitability guarantee or actual broker backtest.

## Strategy 1: XAU opening-range continuation

    python -m research.xau_opening_range.fixture

Synthetic 13:00?13:30 UTC range, completed 13:45 breakout signal, next-open entry and fixed 14:45 exit in the fabricated evaluator; 240 eligible slots, 90 signals, matched time/volatility/direction null and assumed 2/5/10bp costs. No-drift synthetic candidate at 5bp costs -2.725874bp per signal, matched null -5.236638bp; at 10bp -7.725874bp. Artificial positive-control drift deliberately engineered after signal is detected (5bp +9.276340bp), not a market edge. No allocation or trading authority.

## Included modules

- Native E003 research source and static/fake QA (rejected/inconclusive; not deployable approval).
- BTC/XAU read-only demo observer source and fake adapter tests (no compiled binary or actual capture).
- Native non-trading ledger smoke source, Python reference, strict receipt gate and semantic discriminators (actual Strategy Tester execution still unverified).
- Synthetic custom-symbol fixture generator/manifest QA, corrected clock/DST input guard, hypothetical contract checks, ownership quarantine.
- Synthetic economic label and determinism fixes, scheduled-opportunity evaluator, matched estimator controls, one-sided maxT selection adjustment.
- Proposed E007 synthetic ingestion/causality fixture (not frozen or approved); synthetic impulse control benchmark and XAU opening-range strategy harness.

See each module HANDOUT/README for exact results and limits. E005 remains parked. The integrated tests verify offline mechanics only, not broker data, real-tick parity, remote execution, order safety, financial outcomes or market profitability. The native research and observer source files are not instructions to install or enable them. No use of active terminal or demo account in this integration.

## Provenance and evidence

This is assembled from public tracked source bytes on a separate unmerged branch. Base commit and source refs are recorded. The actual local test transcript accompanies this candidate under release/OFFLINE_TEST_RESULT.txt; a separate clean-extraction run is required before sharing. Do not confuse these synthetic tests with Codex's inaccessible build or market verification. No secrets/binaries should be added.
