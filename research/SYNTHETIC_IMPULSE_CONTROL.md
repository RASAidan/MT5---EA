# Synthetic liquidation impulse continuation control (handoff to Codex)

Purpose: verify a prospective event-driven label/economic outcome pipeline
using **invented** timestamps, impulses and prices. No native MT5, real quotes,
market data, accounts or trading. This is not a third strategy admission, not an
E007 validation, not an E005 revival, and not proof of a liquidation edge.

## Frozen synthetic design

- Seed 20261230, 64 pairs /128 nonoverlapping opportunities, one hourly slot per
  arm, predetermined direction (+/- alternating) and volatility bucket. Event
  arm gets a hypothetical signed z=3.0 liquidation impulse (short-liquidation
  direction positive, long-liquidation direction negative). Control has no
  observed event on complete synthetic tape, matched direction and volatility.
  z threshold strict >2.5 and <=300s event age. Baseline end strictly precedes
  event; event time <= receipt time <= scheduled decision. This fixture injects
  an already-computed synthetic z; it does NOT implement an actual historical
  rolling z or certify complete market feeds.
- Common matched shock +/-4 or +/-12 bp (volatility bucket) plus independent
  seeded arm residual +/-3 bp. Null planted increment 0; planted world +8 bp
  to event outcomes only, same seeds and schedule. No selection based on returns.
- Entry label first quote receipt after decision, and exit first quote receipt
  after entry receipt +1800s. Both vendor and receipt clocks must respect
  causality and 5s wait limit; malformed/duplicate receipt order, late/cached
  quotes, missing tape or pair data block the cohort. Never replace an
  unavailable first quote with favorable later quote. Nonoverlap checked on
  actual entry/exit receipts.
- Integer price units, reference 10,000, one unit = one bp of reference notional.
  Long/short sign applied to midpoint move, then subtract one full round-trip
  spread plus one round-trip fee (base: spread2 + fee1 = 3bp; stress: spread6 +
  fee2 + 1bp adverse fill each side = 10bp). Every eighth pair gap: entry delayed
  to 3s and adverse 2bp mid move, exit delayed 3s and adverse 4bp mid move. Those
  mids already include 6bp gap cost: never double-charge. This is intentionally
  deterministic fictitious cost modeling, not calibration. No funding, queue,
  real bid/ask, depth, partial execution, fees or latency claims.

## Executed result (exact bp, 64 pairs per cell)

| World | Costs | Event mean net | Control mean net | Paired delta | Event total | Control total |
|---|---|---:|---:|---:|---:|---:|
| Null | base | -3.875 | -4.71875 | +0.84375 | -248 | -302 |
| Null | stress | -10.875 | -11.71875 | +0.84375 | -696 | -750 |
| Planted +8 | base | +4.125 | -4.71875 | +8.84375 | +264 | -302 |
| Planted +8 | stress | -2.875 | -11.71875 | +8.84375 | -184 | -750 |

Exact analytical expectations in this synthetic model: null -3.75bp per arm
(base) / -10.75bp (stress), paired 0. Plant +4.25/-2.75 event mean, unchanged
controls, paired +8. Observed null difference +0.84375 is finite-seed residual
noise, not discovered edge. Plant increases every event outcome by exactly 8bp.
Even knowing an actual favorable increment in the invented model, stress
costs erase absolute expectancy. Relative outperformance is insufficient.

Commands:
    python -B -m research.synthetic_impulse_control
    python -B -m unittest discover -s tests -p test_synthetic_impulse_control.py -v

9/9 tests passed. Capturing actual prospective impulses requires independently
verified event units and complete lagged baseline, timestamps, reconnect/gap
policy, receipt clock uncertainty, actual broker contract and fees, a frozen
candidate/negative-control opportunity schedule, independent event-level
sampling/inference and genuinely untouched validation. This deterministic
fixture has no statistical significance, no estimated hit odds, and no market
performance inference. Preserve as a unit control only. No real or sealed
data required.
