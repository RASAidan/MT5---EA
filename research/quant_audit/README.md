# Offline scheduled-opportunity evaluator (synthetic QA only)

Run from checkout root:

    python -m unittest discover -s tests -v
    python -m research.quant_audit.examples

No runtime dependencies outside Python standard library (Python 3.10+). No market data, exchange/broker access, account settings, sealed split, trade logic or strategy optimization. This branch is an evaluator prototype, not a strategy.

## Pre-registered record contract

Supply an independently frozen manifest of scheduled opportunity keys, not IDs derived retrospectively from successful records. Every key must have exactly one candidate/control pair; missing or extra keys fail validation. Reference notional is fixed positive for both arms of the pair, before knowing fills. Candidate and control carry UTC scheduled half-open window [start,end), cohort, direction, volatility bucket and eligibility. This prototype requires exact match on ISO week, weekday, UTC time-of-day, holding window duration, direction, volatility bucket and cohort, effectively same scheduled slot for each arm. Control selection and eligibility must have been frozen independently of outcomes; the evaluator validates labels but cannot establish their provenance. Within each arm/cohort all windows must be non-overlapping. Different cohorts may overlap, and cross-cohort P&L is not represented as account risk or independent evidence.

Each leg has one trace state:

- executed: all actual gross P&L, costs, initial risk, and actual executed notional supplied, including explicit zero costs only when verified. Costs must include all relevant fees, spread/slippage if not already embedded in fills, swaps/funding, and other charges without double count. The evaluator does not reconstruct cost data.
- verified_skip: confirmed no exposure/execution, explicit zero gross P&L, costs and notional; risk absent. A skip contributes zero opportunity net P&L, not a zero-R position.
- incomplete: no invented numeric outcome, explicit finite hypothetical net-opportunity-bps scenario low/high. Unknown missing data is not a skip or a proven zero. If no defensible scenario can be specified, fail validation instead of pretending loss is bounded.

## Metric definitions

Net P&L = gross P&L - cost. Scheduled opportunity bps = 10,000 x net P&L / common reference notional. Primary comparison is arithmetic mean paired candidate-control net opportunity bps across the WHOLE manifest, never mean of successful fills only. For fully observed data, verified skips count as zero. Actual executed-notional bps and position R = net P&L / initial dollar risk are diagnostics over executed traces, distinct denominators and sampling sets; never substitute their means for the paired primary estimate. Known cohort dollar P&L is subtotal across observed legs; scenario low/high complete the missing traces hypothetically, not as guaranteed payout or risk bounds.

Any incomplete trace sets primary paired estimate and bootstrap interval to null. Complete-case estimate is diagnostic-only. For each pair, hypothetical worst/best delta is candidate low minus control high / candidate high minus control low. Mean these over every scheduled opportunity. This is sensitivity over declared finite scenarios, NOT a mathematical worst loss, a confidence interval, a claim of bounded losses or proof of robustness. Real leveraged losses can exceed these inputs.

When every pair is observed, bootstrap whole ISO calendar weeks with replacement (fixed seed 20261230, default 2,000 replications), preserving the paired observations and all same-week clusters. Use equal opportunity weights within drawn block sample; percentile 2.5/97.5% interval. Fewer than two weeks yields null. Two weeks is merely runnable, not adequate evidence. Actual study protocol requires independent sample/regime gates, an untouched evaluation set, block-size sensitivity, and multiple-testing treatment. No promotions allowed by this module.

## Counterexamples reproduced

A: two synthetic candidate positions earn +$2 (risk $1) and -$10 (risk $10). Mean R = +0.5, but equal $1,000 scheduled and executed notional yields paired net -40bps and total -$8 (matched controls net zero). A superficially positive R average is not account-dollar expectancy.

B: one observed pair +20bps, one candidate incomplete, verified-zero controls. Naive complete-case mean +20bps. Explicit hypothetical missing-leg scenarios [-100,-30]bps produce full-schedule mean delta scenarios [-40,-5]bps and cohort P&L scenarios [-$8,-$1]. Main estimate/interval rejected, not promoted.

10 deterministic tests cover manifest omissions/unexpected rows, matching eligibility and overlap, verified skips, missing costs/unknown traces, paired scenario extrema, independent cohort subtotals, cost-adjusted counterexample, non-UTC/invalid notional, and fixed-seed whole-week bootstrap.

## Limitations before any market-data integration

Actual random-control assignment, event timestamp lineage, immutable schedule hash, raw fill/cost reconciliation, independent cohort selection, overlap across shared-capital assets, bootstrap calibration and multiple hypothesis control are external requirements. This synthetic evaluator alone cannot detect mislabeled eligibility, unreported trades, wrong costs or a tampered upstream schedule. It has no approval/deployment path.
