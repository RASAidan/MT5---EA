"""Synthetic scheduled-opportunity evaluation. No market data or trading APIs."""
from dataclasses import dataclass
from datetime import datetime, timezone
import math
import random
from collections import defaultdict
from statistics import mean

SEED = 20261230
TRACE = {"executed", "verified_skip", "incomplete"}


@dataclass(frozen=True)
class Leg:
    start: datetime
    end: datetime
    side: str
    volatility_bucket: str
    cohort: str
    eligible: bool
    trace: str
    gross_pnl: float | None = None
    cost: float | None = None
    initial_risk: float | None = None
    executed_notional: float | None = None
    # Explicit finite net-opportunity-bps scenarios, NOT hard risk bounds.
    sensitivity_bps: tuple[float, float] | None = None


@dataclass(frozen=True)
class Opportunity:
    key: str
    reference_notional: float
    candidate: Leg
    control: Leg


def finite(x):
    return x is not None and math.isfinite(x)


def utc(t):
    return t.tzinfo is not None and t.utcoffset() == timezone.utc.utcoffset(t)


def week(t):
    y, w, _ = t.isocalendar()
    return y, w


def validate_leg(leg):
    if (not utc(leg.start) or not utc(leg.end) or leg.end <= leg.start
            or not leg.eligible or leg.side not in {"long", "short"}
            or not leg.volatility_bucket or not leg.cohort or leg.trace not in TRACE):
        raise ValueError("invalid or ineligible scheduled leg")
    if leg.trace == "executed":
        if (not all(finite(x) for x in (leg.gross_pnl, leg.cost, leg.initial_risk, leg.executed_notional))
                or leg.cost < 0 or leg.initial_risk <= 0 or leg.executed_notional <= 0
                or leg.sensitivity_bps is not None):
            raise ValueError("executed trace incomplete or invalid")
    elif leg.trace == "verified_skip":
        if (leg.gross_pnl != 0 or leg.cost != 0 or leg.initial_risk is not None
                or leg.executed_notional != 0 or leg.sensitivity_bps is not None):
            raise ValueError("skip requires explicit zero cash and notional")
    else:
        if any(x is not None for x in (leg.gross_pnl, leg.cost, leg.initial_risk, leg.executed_notional)):
            raise ValueError("incomplete trace cannot masquerade as known performance")
        if (leg.sensitivity_bps is None or len(leg.sensitivity_bps) != 2
                or not all(finite(x) for x in leg.sensitivity_bps)
                or leg.sensitivity_bps[0] > leg.sensitivity_bps[1]):
            raise ValueError("incomplete trace requires explicit finite ordered scenarios")


def validate(records, expected_keys):
    expected_keys=tuple(expected_keys)
    if not expected_keys or len(set(expected_keys)) != len(expected_keys):
        raise ValueError("missing or duplicate preregistered schedule")
    if not records or len({r.key for r in records}) != len(records):
        raise ValueError("empty or duplicate opportunities")
    if {r.key for r in records} != set(expected_keys):
        raise ValueError("scheduled opportunity missing or unscheduled record present")
    scheduled = defaultdict(list)
    for r in records:
        if not r.key or not finite(r.reference_notional) or r.reference_notional <= 0:
            raise ValueError("invalid reference notional")
        a, b = r.candidate, r.control
        validate_leg(a)
        validate_leg(b)
        # Match time-of-day, weekday, week, direction, volatility and cohort.
        # Same-week pairing allows one weekly block to preserve both legs.
        if a.end-a.start != b.end-b.start or (week(a.start), a.start.weekday(), a.start.time(), a.side, a.volatility_bucket, a.cohort) != (
                week(b.start), b.start.weekday(), b.start.time(), b.side, b.volatility_bucket, b.cohort):
            raise ValueError("control does not match preregistered eligible strata")
        for label, leg in (("candidate", a), ("control", b)):
            scheduled[label, leg.cohort].append((leg.start, leg.end, r.key))
    for windows in scheduled.values():
        windows.sort()
        if any(x[1] > y[0] for x, y in zip(windows, windows[1:])):
            raise ValueError("overlapping opportunities in same cohort/arm")


def net(leg):
    return leg.gross_pnl-leg.cost if leg.trace != "incomplete" else None


def bounds(leg, notional):
    x = net(leg)
    return (x/notional*10000, x/notional*10000) if x is not None else leg.sensitivity_bps


def percentile(xs, p):
    ordered = sorted(xs)
    at = (len(ordered)-1)*p
    i = int(at)
    return ordered[i] + (ordered[min(i+1,len(ordered)-1)]-ordered[i])*(at-i)


def weekly_bootstrap(rows, trials=2000):
    """Rows: (ISO year/week, observed paired bps). Whole weeks resampled."""
    blocks = defaultdict(list)
    for w, x in rows:
        blocks[w].append(x)
    keys = sorted(blocks)
    if len(keys) < 2 or trials < 2:
        return None
    rng = random.Random(SEED)
    sample_means = []
    for _ in range(trials):
        draw = [x for __ in keys for x in blocks[rng.choice(keys)]]
        sample_means.append(mean(draw))
    return [percentile(sample_means,.025), percentile(sample_means,.975)]


def evaluate(records, expected_keys, trials=2000):
    validate(records,expected_keys)
    known_pairs = []
    delta_lo, delta_hi = [], []
    cohort = defaultdict(lambda: {
        "opportunities": 0, "candidate_known_pnl": 0., "control_known_pnl": 0.,
        "candidate_executed": 0, "control_executed": 0, "candidate_skip": 0,
        "control_skip": 0, "candidate_incomplete": 0, "control_incomplete": 0,
        "candidate_pnl_scenario_low": 0., "candidate_pnl_scenario_high": 0.,
        "control_pnl_scenario_low": 0., "control_pnl_scenario_high": 0.})
    rs = {"candidate": [], "control": []}
    executed_bps = {"candidate": [], "control": []}
    for r in records:
        a,b = r.candidate,r.control
        al,ah = bounds(a,r.reference_notional)
        bl,bh = bounds(b,r.reference_notional)
        delta_lo.append(al-bh)
        delta_hi.append(ah-bl)
        if net(a) is not None and net(b) is not None:
            known_pairs.append((week(a.start), al-bl))
        c = cohort[a.cohort]
        c["opportunities"] += 1
        for label, leg, lo, hi in (("candidate",a,al,ah),("control",b,bl,bh)):
            status = "skip" if leg.trace == "verified_skip" else leg.trace
            c[label+"_"+status] += 1
            c[label+"_pnl_scenario_low"] += lo*r.reference_notional/10000
            c[label+"_pnl_scenario_high"] += hi*r.reference_notional/10000
            if net(leg) is not None:
                c[label+"_known_pnl"] += net(leg)
            if leg.trace=="executed":
                rs[label].append(net(leg)/leg.initial_risk)
                executed_bps[label].append(net(leg)/leg.executed_notional*10000)
    complete = len(known_pairs)==len(records)
    paired = mean([x for _,x in known_pairs]) if known_pairs else None
    return {
        "opportunities": len(records), "fully_observed_pairs": len(known_pairs),
        "iso_weeks": len({week(r.candidate.start) for r in records}),
        "status": "complete_trace" if complete else "incomplete_trace_reject_inference",
        "paired_mean_net_opportunity_bps": paired if complete else None,
        "complete_case_diagnostic_only_bps": paired,
        "paired_scenario_sensitivity_bps": [mean(delta_lo),mean(delta_hi)],
        "weekly_block_bootstrap_95": weekly_bootstrap(known_pairs,trials) if complete else None,
        "bootstrap_seed": SEED, "bootstrap_trials": trials,
        "position_R_diagnostic_mean": {k:mean(v) if v else None for k,v in rs.items()},
        "executed_notional_bps_diagnostic_mean": {k:mean(v) if v else None for k,v in executed_bps.items()},
        "cohort_pnl": dict(cohort),
        "promotion": "not_evaluated_no_promotions",
        "sensitivity_disclaimer": "Hypothetical finite input scenarios only, not hard loss bounds."
    }
