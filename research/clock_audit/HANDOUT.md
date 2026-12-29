# Q012 clock/session safety fixture: synthetic only

Run from this separate research checkout:

    python -m unittest discover -s tests -v

Python standard library zoneinfo; this Windows environment supplied tzdata 2025.3. Twenty synthetic tests passed (14 inherited, 6 QC-006 malformed-input regressions). No market data, broker connection, MetaTrader launch, orders, sealed rows or strategy changes. E005 stays parked. E003 remains rejected/inconclusive.

## Exact source relationship

The current public E003 Session.mqh maps server time to UTC as `server-offset_mins*60` and enables the half-open UTC window [14:00,15:00). Its offset input is invalid by default (9999), must be an explicit whole hour in +/-14h, and remains fixed over a run. This fixture mirrors those two arithmetic rules. The additional trusted UTC-anchor validation, monotonic observation gate and timezone hypotheses are offline checks, NOT implemented features of native EA. No actual native timer, broker-offset or MQL tester behavior is established.

## Hypotheses (not XM specifications)

- London civil time: Europe/London, UTC+0 winter and UTC+1 summer.
- London-plus-2h hypothetical server: London civil display plus two hours, UTC+2 winter and UTC+3 summer.
- New-York-plus-7h hypothetical server: America/New_York civil display plus seven hours, also UTC+2 winter and UTC+3 summer, but following US DST transitions.

The last two agree throughout much of a year. During the US/UK mismatch windows in spring and autumn they diverge by one hour. Exact transition instants tested:

| Year | US spring UTC 07:00 | UK spring UTC 01:00 | UK fall UTC 01:00 | US fall UTC 06:00 |
| --- | --- | --- | --- | --- |
| 2021 | Mar 14 | Mar 28 | Oct 31 | Nov 7 |
| 2022 | Mar 13 | Mar 27 | Oct 30 | Nov 6 |
| 2023 | Mar 12 | Mar 26 | Oct 29 | Nov 5 |

Example: 2023-03-20 14:00 UTC displays 17:00 under New-York-plus-7 and 16:00 under London-plus-2. Applying a fixed +120-minute offset to that hypothetical 17:00 server display reconstructs 15:00 UTC and incorrectly misses the [14:00,15:00) entry window. Conversely a wrong +180-minute offset on a London-plus-2 display misplaces it earlier. The independent UTC anchor rejects contradictory mapping; the native arithmetic alone does not.

At the 2023-11-05 US fallback, 05:30 UTC and 06:30 UTC both display 08:30 under New-York-plus-7 (offsets +180 and +120 respectively). At the 2023-10-29 UK fallback, 00:30 UTC and 01:30 UTC both display 03:30 under London-plus-2. Identical server wall strings are NOT duplicate UTC instants. An unanchored duplicate hour cannot be disambiguated from display alone. Both spring transitions also skip a displayed hour while UTC moves forward by one second. The fixture accepts monotonic UTC, rejects reverse UTC, and does not conflate legitimate repeated second-level ticks with a second daily attempt.

## Operational checks and limitations

- Exact window boundaries: 13:59:59 excluded, 14:00 included, 14:59:59 included, 15:00 excluded.
- No tick in the entire decision hour means no retroactive entry after 15:00; first verified tick within the next UTC decision hour may qualify. Server midnight does not define UTC day. Synthetic gate holds an in-memory UTC-day set; native restart persistence is not demonstrated.
- Missing UTC anchor, missing/invalid configured offset, disagreement between configured offset and anchored UTC, contradictory hypothetical rule, or backwards UTC are rejected. The anchor is explicitly trusted fixture evidence, not inferred from server wall time or clock names.
- To establish actual broker clock policy, independent receipt/server UTC mapping, boundary and transition-day observation, symbol session schedule, bar timestamps and gap validation are required. Unknown or contradictory intervals stay excluded. For a fixed-offset tester, segment only at verified offset changes, discard transition-day evidence and never silently apply a timezone label or use market-data lookahead. Broker D1 candles may have different day boundaries from UTC bars. No claim about XM's actual offset, holiday sessions or execution fills follows from these tests.

## QC-006 malformed input boundary

DecisionGate.observe now returns explicit clock_unknown_or_contradictory for malformed observation object, missing/non-datetime UTC or server wall, aware/fractional server display, invalid or unhashable hypothetical rule, booleans, nonintegral/unknown/out-of-range offset, or contradictory mapping. It leaves UTC cursor and attempted-day set unchanged. A subsequent valid observation still qualifies normally. Pure arithmetic/verification helpers intentionally raise a normalized ValueError for invalid arguments; the public decision gate converts it to UNKNOWN instead of uncaught AttributeError or TypeError. The synthetic observation helper distinguishes an omitted offset (derive the declared artificial rule) from explicit None (unknown, never default). No broker clock or native EA behavior is validated by this fix.
