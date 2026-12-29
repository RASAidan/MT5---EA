# Synthetic all-scheduled estimator controls

No actual market data, account, trades, broker access, strategy, E005, sealed rows or native execution. Three artificial stochastic worlds check the existing **quant_audit** evaluator (base 4784578); not proof of a real edge or confidence-interval calibration.

Reproduce from this independent checkout:

    python -B -m research.estimator_controls.harness
    python -B -m unittest discover -s tests -v

## Frozen common calendar and exact worlds

Master schedule: 462 fabricated UTC M15 raw slots, weeks cycling through 12/15/18/21/24 opportunities before fixed 45min cooldown; yields 154 scheduled IDs across 26 weeks. E007-style exact UTC IDs, decision is M15 close+2s, fixed synthetic 30min window, no overlap. Schedule declared before first timestamp; same master IDs and hash across all worlds, both arms, every replicate. No function of signal/selection/fill; no signal-triggered cooldown. All verified skips are explicit zero-cash rows and occupy master opportunities. Dropping unselected rows rejects the frozen manifest. Dates identify synthetic calendar only.

Let U be independent symmetric ±4bps future outcome, A and B separately independent p=1/2 Bernoulli selection bits visible at decision. Synthetic fee is 1bp per selected arm, reference $10,000 (so $1 equals 1bp); fixed quantity/cash convention, no real transaction. Using the same U for both arms preserves contemporaneous pairing. Future outcomes/selection bits use separate deterministic PRNG streams across 96 replications; stipulated IID mechanism is an artificial premise, **not** an assumption about market data.

- Null: candidate A(U-1), control B(U-1). Exact expected candidate/control each -0.5 bps after costs, paired delta 0. Positive **and** negative single paths expected; no assertion any null path must lose.
- Planted: candidate A(U-1+2), same control. Exactly +2bps **per selected** candidate gives +1bp expected **per scheduled opportunity**, not +2. Exact candidate +0.5/control -0.5. Pairing same seed makes realized planted-minus-null shift 2 × selected fraction, checked directly against evaluator. This tests denominator dilution and cost-adjusted dollars.
- Deliberate future leak: candidate selection C=1(U>0), wrongly using outcome revealed at window end; control B. If unsafe arithmetic used it would yield exact candidate +1.5/control -0.5, paired +2bps. Explicit future-only provenance and availability after decision are rejected before evaluator; an isolated naive diagnostic is shown only to demonstrate optimism, never approved output. This catches known late timestamps/provenance—not dishonest upstream metadata or undisclosed leakage.

Exact moments are enumerated over all 8 equally likely U,A,B combinations using rational arithmetic. Paired variance null/planted = 17/2 bps², future-leak diagnostic = 9/2. Monte Carlo SE for 96-rep mean = sqrt(variance/(154×96)). Existing evaluator takes arithmetic mean over whole manifest (not selected fills), common week-paired percentile block bootstrap with its own fixed 20261230 seed. World seed base 20261230, increments 10007, 96 fixed reps, 256 bootstrap draws per path. No hyperparameter tuning. Wilson intervals describe finite-Monte-Carlo uncertainty of observed coverage, not real-strategy uncertainty or joint family control.

## Fixed diagnostic result

| World | Exact scheduled paired delta, bps | Mean estimate, bps | MC SE, bps | Positive/negative paths | 95% interval empirical coverage | Positive lower bound |
|---|---:|---:|---:|---:|---:|---:|
| Null | 0 | -0.0157603 | 0.0239780 | 49/47 | 90/96 (93.75%) | 2/96 |
| Planted | 1 | +0.9893804 | 0.0239780 | 96/0 | 87/96 (90.625%) | 95/96 |
| Future-only leak | +2 unsafe only | +1.9970915 unsafe only | 0.0174466 | not scored | not scored | blocked 96/96 |

Mean biases are -0.657 and -0.443 MC standard errors for null/planted. Null coverage Wilson 95% [87.03%,97.10%], planted [83.13%,94.989%]. The planted percentile-week bootstrap appears somewhat undercovered in this deliberately simple construction; finite reps/draws and cluster count matter. **Do not call the 95% interval calibrated**, do not promote based on these toy worlds. Future leakage diagnostic mean was near its mathematical +2 expectation; approved estimate null across all 96 attempts.

Separate actual evaluation requires immutable causal input provenance, independent matched selection and nonoverlap, full cost/fill receipts, robust dependence/family inference and fresh holdout data under owner approval. These worlds cannot reproduce actual quote/execution constraints, serial correlation, regime clustering, gaps or omitted strategy selection. They are engineering/statistical negative/positive controls only.
