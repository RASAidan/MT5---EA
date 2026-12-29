# Fabricated observed-session source generator (native proof still pending)

Requires Python standard library only. This is a source-only fabricated fixture for the standalone XAU virtual observer, based exactly on 6f382da. No generated CSV is checked in. It never launches MetaTrader or imports anything.

Offline test: python -B -m unittest discover -s tests -p test_xau_observed_fixture.py -v

Generate to a **new private temporary folder** only:
  python -B -m research.xau_native_virtual.observed_fixture --fabricated-only --profile main --output <new-folder>

Repeat with entry_gap and exit_gap, separate new folders. Output is deterministic two-column quote-side prices on a 0.01 lattice in standard MetaTrader tick TSV (date, time, bid, ask, last, volume), matching M1 TSV (bid OHLC, tick count, min observed spread in points), expected_observer_schedule.json and SHA-256 manifest. All dates/prices are invented; no historical or live series.

- Main: 20 complete weekday warmups then strict long, strict short, inside, exact-high equality, and 40-second intrahold gap control. Each valid weekday slot opens exactly at UTC start, last quote 10s before boundary, quotes every 10s, 13:45 first eligible observation and 14:45 fixed exit. Range width equals median for long/equality and is lower for short. Main gross outcomes are 4.79367235 and 4.80384307 synthetic bps, not expected market returns. Inside/equality verified zero, malformed gap UNKNOWN.
- Entry-gap independent profile: 20 warmup days then first 13:45 quote at +11 seconds, invalid first holding slot; entry UNKNOWN, outcome UNKNOWN, width count resets.
- Exit-gap independent profile: 20 warmup days then valid entry and all seven complete slots but first exit at +15 seconds, outcome UNKNOWN and no backfill. This is independent of holding-gap warmup resets.
- Expected schedule records explicit UTC milliseconds, required events/reasons, widths, sides, quality, day counts and quote prices. Dynamic journal/run ID and monotonic fields cannot be precomputed. Compare semantic key fields; never confuse reference expectations with native receipts.

Manifest declares exact synthetic symbol XAU_SYNTH_QA_ONLY, bid chart, 2 digits/point 0.01, min/step 0.01, volume max 1, fabricated contract size 100, UTC offset 0 and research-only inputs. Platform quote sessions and lot properties must be independently verified if later authorized; no broker parity. Tick import format: https://www.metatrader5.com/en/terminal/help/trading_advanced/custom_instruments . Tick and M1 histories can be changed by platform import/normalization; actual OnTick coverage must be validated. The tester may shift dates for history warmup; any such shift requires actual observed row reconciliation or separate fabricated preload extension, not assuming prior bars count toward 20-session warmup.

No native execution, import, login, real symbol, network/market history, financial order, E005, or sealed data. Do not run/import in a terminal without separate owner approval and a verified isolated no-login environment. No financial-performance inference.
