"""Bounded, synthetic generator paths and reference E003 entry-gate arithmetic.

Not an alternative signal: constants checked against frozen native gate
0de135c Signal.mqh; no broker API, native EA or tester execution.
"""
from datetime import timedelta
import math

PROFILES = ("baseline", "qualifying_long", "qualifying_short", "qualifying_gap", "wide_spread")
EXPECTED = {
    "qualifying_long": (1, "qualifies_to_sizing"),
    "qualifying_short": (1, "qualifies_to_sizing"),
    "qualifying_gap": (2, "no_decision_tick"),
    "wide_spread": (1, "wide_spread"),
}


def profile_spec(original, profile, warmup_minutes):
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError("unknown synthetic QA profile")
    spec = dict(original)
    if profile == "baseline":
        return spec
    day, reason = EXPECTED[profile]
    spec.update(
        qa_profile=profile,
        qa_impulse_start_index=warmup_minutes+(day-1)*1440+720,
        qa_direction=-1 if profile == "qualifying_short" else 1,
        spread_points=100 if profile == "wide_spread" else 1,
    )
    return spec


def qa_close_ticks(i, spec):
    # Prior trend: one tick per 4 hours. On the selected date, 12:00–14:00
    # rises/falls by precisely 480 additional ticks; never fit to market data.
    ramp = max(0, min(120, i-spec["qa_impulse_start_index"]+1))
    return spec["base_ticks"] + spec["qa_direction"]*(i//240 + 4*ramp)


def audit_profile(symbol, year, profile):
    """Compute a few local H1/D1 aggregates from generator integer M1 bars.

    At most ~45k rows, no full year generation, storage, runtime or fills.
    Uses the exact bars that expected_rows() would produce in the relevant
    window. Computes independent closed-bar E003 arithmetic, not an MQL run.
    """
    from .fixture import plan, fixture_spec, bar_ticks

    if profile not in EXPECTED:
        raise ValueError("bounded branch audit needs an explicit QA path")
    start, test_start, _, (ga, gb) = plan(symbol, year)
    day, _ = EXPECTED[profile]
    spec = fixture_spec(symbol, year, profile)
    dstart = int((test_start+timedelta(days=day-1)-start).total_seconds()//60)
    noon = dstart+720
    gap_lo = int((ga-start).total_seconds()//60)
    gap_hi = int((gb-start).total_seconds()//60)

    def aggregate(idx, n):
        first = last = high = low = None
        for i in range(idx, idx+n):
            if gap_lo <= i < gap_hi:
                continue
            o, h, l, c = bar_ticks(i,spec)
            first = o if first is None else first
            last = c
            high = h if high is None else max(high,h)
            low = l if low is None else min(low,l)
        return None if first is None else (first,high,low,last)

    h = []
    i = noon+60   # 13:00 opening bar, last closed bar at the decision time.
    while len(h)<243:
        bar = aggregate(i,60)
        if bar is not None:
            h.append(bar)
        i -= 60
    h.reverse()
    d = [aggregate(dstart+(k-21)*1440,1440) for k in range(21)]
    if any(b is None for b in d):
        raise ValueError("unexpected daily fixture hole")

    def tr(b, prev):
        return max(b[1]-b[2],abs(b[1]-prev),abs(b[2]-prev))

    # Integer tick units cancel in threshold comparisons; log prices likewise.
    daily = sum(tr(d[k],d[k-1][3]) for k in range(1,21))/20
    hourly = sum(tr(h[k],h[k-1][3]) for k in range(229,243))/14
    impulse = h[242][3] - h[241][0]
    slow = math.log(h[240][3]/h[0][3])
    if daily <= 0 or hourly <= 0:
        pre_gate = "zero_range"
    elif abs(impulse) < .25*daily:
        pre_gate = "weak_impulse"
    elif impulse * slow <= 0:
        pre_gate = "trend_mismatch"
    elif spec["spread_points"] > .10*hourly: # here point == tick size == .01
        pre_gate = "wide_spread"
    else:
        pre_gate = "qualifies_to_sizing"
    no_tick = gap_lo <= dstart+840 and dstart+900 <= gap_hi
    return {
        "day": day, "path": "no_decision_tick" if no_tick else pre_gate,
        "shadow_gate_if_tick": pre_gate, "impulse_ticks": impulse,
        "daily_atr_ticks": daily, "hourly_atr_ticks": hourly,
        "trend_log": slow, "spread_points": spec["spread_points"],
        "side": 1 if impulse > 0 else -1 if impulse < 0 else 0,
    }
