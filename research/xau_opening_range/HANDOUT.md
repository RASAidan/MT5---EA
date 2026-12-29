# Synthetic XAU opening-range continuation vs matched null

This is fabricated test machinery only, no historical gold rows, actual market feed, accounts, orders, terminal, MT5 or broker costs. E005 remains parked; no experiment promotion, forecast or allocation. The fixed UTC schedule is a proposed research rule, not actual XAU session hours.

## Reproduce

    python -m research.xau_opening_range.fixture
    python -m unittest discover -s tests -v

Python standard library only. Seven tests passed in 2.993s. Synthetic seed 20261230, matched null seed 131500, 2,000 draws. 52 artificial weekdays-only weeks / 260 sessions starting 2021-01-04, 20 warmup, 240 eligible scheduled slots. No market history or price assumptions inferred from these dates.

## Fixed candidate and null

- Seven synthetic 15-minute bars per scheduled session, 13:00 UTC through 14:45 UTC. Opening range is high/low of first two complete bars (13:00?13:30). Signal solely from third completed bar close at 13:45: above opening high => +1 continuation, below opening low => -1, equality/inside => no signal. Do not use subsequent bars. All bars must be valid and exactly contiguous UTC; missing/reordered/incomplete schedule fails closed.
- Evaluate signed simple notional return from NEXT bar open 13:45 to close of fourth holding bar at 14:45. Fixed horizon, no stop/TP simulation, no fill or slippage claim. Subtract hypothetical round-trip cost 2, 5, 10 bps per signal. No-signal slots have zero P&L and are retained in per-scheduled-slot metric. No leverage.
- Volatility strata: current opening-range width bps (known before signal) vs median of preceding 20 completed opening ranges, high/low. Each null draw selects same count of unique eligible sessions without replacement within each stratum, same 13:45/14:45 horizon, random assignment preserving exact signal side count per stratum. Candidate signal days are eligible for random selection; this tests a time/vol-matched selection/direction benchmark, not a tradable randomized strategy. Both arms pay identical assumed costs. Report mean and empirical 5th/95th null draws; upper-tail fraction is mechanical diagnostic, not calibrated market p-value.
- Two fabricated series: independent zero-drift innovations, and a deliberately engineered positive control adding +3 bps/bar in the signal direction ONLY after completed signal (same seed, identical signal dates/volatility strata). This validates detection mechanics, not an observed edge.

## Exact results

Both fixtures yield 90 signals (high-vol 22 long/16 short; low-vol 30 long/22 short), 150 no-signal slots. Candidate gross returns: no predictable drift +2.274126 bps per signal; engineered continuation +14.276340. Average matched null gross: -0.236638 and -0.121262 respectively.

| Synthetic scenario | Round-trip cost | Candidate net bps/signal | Matched null net bps/signal | Candidate net bps/scheduled slot |
|---|---:|---:|---:|---:|
| No predictable drift | 2 | +0.274126 | -2.236638 | +0.102797 |
| No predictable drift | 5 | -2.725874 | -5.236638 | -1.022203 |
| No predictable drift | 10 | -7.725874 | -10.236638 | -2.897203 |
| Engineered positive control | 2 | +12.276340 | -2.121262 | +4.603628 |
| Engineered positive control | 5 | +9.276340 | -5.121262 | +3.478628 |
| Engineered positive control | 10 | +4.276340 | -10.121262 | +1.603628 |

At 5 bps no-drift candidate's null-draw 5/95 interval is [-7.856075,-2.663100] bps and mechanical upper-tail fraction 0.058471; engineered control interval [-8.233054,-1.982469], tail 0.000500. A positive difference versus a cost-losing null is NOT itself positive absolute expectancy. No-drift synthetic candidate fails 5/10 bp profitability. Engineered known drift is detected through all hypothetical cost cases as intended. Neither is evidence about XAU.

## Before any real research

Need frozen candidate/manifest, independently verified actual XAU session/server UTC/DST, session locks/holidays, bid/ask next-tick fill model, actual costs/contract specs, authorized chronological data with embargo and untouched out-of-sample, missing-opportunity sensitivity, matched/randomized controls with regime and dependence-aware statistical gates, multiple testing accounting and independent review. The toy has independent artificial sessions and no regime persistence, tail fills, risk sizing, margin, stops or broker behavior. No real deployment, trading authority or calibrated inference follows.

Tests: future mutation cannot affect signal; identical signal schedule across synthetic controls; matched side/vol counts and no duplicate control days; no-signal denominator/cost; engineered positive control; missing/reordered/non-UTC session refusal; deterministic repeat. No account or native EA changes.
