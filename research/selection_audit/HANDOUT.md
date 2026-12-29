# Q013 synthetic selection adjustment QA

No market data, broker, MT5, trading or sealed history. E005 remains parked; this branch neither creates nor re-tests a strategy. E003 remains rejected/inconclusive. This is a generic statistical mechanics fixture, not a calibrated inference engine.

## Reproduce

    python -m research.selection_audit.example
    python -m unittest discover -s tests -v

Python standard library only. 21/21 tests passed in 0.612s: 10 inherited quant evaluator tests, 11 selection-adjustment tests.

## Frozen mechanical test

Three artificial variants A/B/C share 26 synthetic ISO weeks and 102 scheduled opportunities per variant. Weekly counts cycle 2,3,4,5,6 (unequal clusters). Manifest is independent of filled outcomes; every variant must have exactly one complete trace for each opportunity. A verified no-fill is explicit zero gross and cost (A=9, B=10, C=9). Missing, incomplete, duplicate or unscheduled cells, unknown costs, nonfinite values, invalid family/week, and zero/undefined original or any bootstrap SE all fail closed **for the whole family**. No imputation or bps/SE unit-mixing fallback.

The synthetic construction uses seed 7331 and fixed shifts A=0.08, B=0.15, C=-0.10 bps, deliberately engineered to exercise a naive-positive/family-negative QA branch. A is the predeclared flip target in the shipped fixture; these are fabricated values selected for testing a mathematical branch, not a scientific pre-registration or evidence from returns. Evaluator resampling seed 20261230, 3,000 draws, one-sided alpha 0.05. No promotion permitted even if a synthetic comparison were positive.

For each variant, let n_w be scheduled opportunity count per week, s_w the sum of cost-adjusted opportunity notional-bps returns. Mean m = sum(s_w)/sum(n_w), not mean of weekly means or filled outcomes only. Cluster CR1 SE = sqrt(W/(W-1)*sum((s_w - n_w*m)^2))/sum(n_w).

Each bootstrap replicate uses the SAME list of W calendar-week draws for ALL variants, preserving contemporaneous dependence and unequal cluster sizes. Compute each replicate mean m*, SE*, studentized centered T*=(m*-m)/SE*. The family max is max(T*_A,T*_B,T*_C), not max absolute T. Individual empirical 95th upper quantiles give naive bootstrap-t critical values; the single 95th upper quantile of maxT gives the family critical. Lower bound = m - critical*original SE (bps). Critical values are dimensionless. The duplicate-variant test verifies identical series produce identical naive and family criticals under common calendar draws.

## Exact fixture results

| Variant | Mean net opportunity bps | Cluster SE bps | Naive t critical | Naive 95% one-sided lower bps | Family 95% one-sided lower bps |
|---|---:|---:|---:|---:|---:|
| A | +0.405367 | 0.196637 | 1.639379 | +0.083004 | -0.099536 |
| B | -0.181900 | 0.331173 | 1.918439 | -0.817235 | -1.032249 |
| C | -0.471795 | 0.241129 | 2.021913 | -0.959338 | -1.090940 |

Shared family maxT critical = 2.567688. A is individually positive by this synthetic mechanical interval but family lower is nonpositive. This is the required selection-adjustment flip, unlike a naive lower already negative before adjustment.

## What this does not establish

No valid small-cluster coverage guarantee, no market edge, no Bayesian probability, and no strategy approval. Twenty-six weeks are adequate for this deterministic mechanics demonstration only. Real inference needs independent untouched evaluation data, immutable opportunity/variant manifest and costs, genuine randomized control selection or preregistered null, verified trace completeness and non-overlap, credible cluster/serial-dependence model, block-length sensitivity, calibrated finite-sample inference, full family (all evaluated variants, not winners), and independent review. Cross-week correlation, regime instability, unequal risk, tail behavior and selection outside the declared family can invalidate inference. Source does not read any market or account data. It returns synthetic mechanics output only.
