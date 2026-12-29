"""Synthetic event-continuation outcome-label control, no market data or orders."""
from dataclasses import dataclass, replace
import json
import random
from statistics import mean
from typing import Optional

SEED = 20261230
N = 64
HOLD = 1800
SLOT = 3600
MAX_WAIT = 5
MAX_EVENT_AGE = 300
MID = 10000  # one integer price unit = one bp of frozen reference notional


@dataclass(frozen=True)
class Event:
    event_sec: int
    receipt_sec: int
    impulse_z_tenths: int  # signed, computed on synthetic, pre-event baseline
    baseline_end_sec: int


@dataclass(frozen=True)
class Quote:
    vendor_sec: int
    receipt_sec: int
    mid_units: int


@dataclass(frozen=True)
class Slot:
    pair_id: int
    arm: str
    decision_sec: int
    direction: int
    event: Optional[Event]
    complete_through_cutoff: bool
    volatility_bucket: str
    quotes: tuple[Quote, ...]


@dataclass(frozen=True)
class Cost:
    half_spread: int
    fee_round_trip: int
    adverse_each_side: int


COSTS = {"base": Cost(1, 1, 0), "stress": Cost(3, 2, 1)}


def classify(slot):
    if not slot.complete_through_cutoff or slot.direction not in (-1, 1):
        return "UNKNOWN"
    if slot.arm == "non_event":
        # Control may have no event as of cutoff; never uses future realization.
        return "MATCH" if slot.event is None else "UNKNOWN"
    if slot.arm != "event" or slot.event is None:
        return "UNKNOWN"
    e = slot.event
    if not (e.baseline_end_sec < e.event_sec <= e.receipt_sec <= slot.decision_sec
            and slot.decision_sec - e.event_sec <= MAX_EVENT_AGE):
        return "UNKNOWN"
    if abs(e.impulse_z_tenths) <= 25 or e.impulse_z_tenths * slot.direction <= 0:
        return "UNKNOWN"
    return "MATCH"


def first_quote(quotes, after_sec):
    # Require receipt strictly after decision/expiry; never use a cached quote
    # generated before that cutoff. Corrupt provenance blocks, not filters.
    if any(q.vendor_sec > q.receipt_sec or q.mid_units <= 0 for q in quotes):
        return None
    if any(b.receipt_sec <= a.receipt_sec for a, b in zip(quotes, quotes[1:])):
        return None
    # Earliest receipt after cutoff governs. A stale cached first quote blocks,
    # even if the next quote is favorable.
    q = next((q for q in quotes if q.receipt_sec > after_sec), None)
    if q is None or not (after_sec < q.vendor_sec <= q.receipt_sec <= after_sec + MAX_WAIT):
        return None
    return q


def label(slot, cost):
    if classify(slot) != "MATCH":
        return None
    entry = first_quote(slot.quotes, slot.decision_sec)
    if entry is None:
        return None
    exit_quote = first_quote(slot.quotes, entry.receipt_sec + HOLD)
    if exit_quote is None:
        return None
    # Directional quote-side P&L; spread paid once per leg, plus fees/adverse fill.
    # Gap is already intrinsic in next eligible mid; never charged twice.
    gross = slot.direction * (exit_quote.mid_units - entry.mid_units)
    return gross - 2 * cost.half_spread - cost.fee_round_trip - 2 * cost.adverse_each_side


def make_world(planted_delta):
    if planted_delta not in (0, 8):
        raise ValueError("only frozen null/planted worlds")
    rng = random.Random(SEED)
    slots = []
    for pair in range(N):
        direction = 1 if pair % 2 == 0 else -1
        vol = "high" if pair % 4 >= 2 else "low"
        shock = rng.choice((-12, 12)) if vol == "high" else rng.choice((-4, 4))
        # Frozen schedule and matching covariates chosen before outcomes.
        # Gap both arms every eighth pair, with adverse first eligible mid.
        gap = pair % 8 == 0
        for arm_i, arm in enumerate(("event", "non_event")):
            t = (pair * 2 + arm_i + 1) * SLOT
            residual = rng.choice((-3, 3))
            move = shock + residual + (planted_delta if arm == "event" else 0)
            entry_delay = 3 if gap else 1
            exit_delay = 3 if gap else 1
            e_sec = t + entry_delay
            x_sec = e_sec + HOLD + exit_delay
            initial = MID + direction * (2 if gap else 0)
            final = MID + direction * (move - (4 if gap else 0))
            # A pre-decision cached quote and a later tempting quote ensure
            # selection is strictly first eligible receipt, not best price.
            quotes = (
                Quote(t - 2, t - 1, MID),
                Quote(e_sec, e_sec, initial),
                Quote(x_sec, x_sec, final),
                Quote(x_sec + 1, x_sec + 1, final + direction * 100),
            )
            ev = Event(t - 5, t - 2, direction * 30, t - 6) if arm == "event" else None
            slots.append(Slot(pair, arm, t, direction, ev, True, vol, quotes))
    return tuple(slots)


def score(slots, cost):
    # Common paired cohort. Any invalid opportunity blocks this tiny fixture;
    # no outcome-dependent replacement, no claiming zero return for unknown.
    if len(slots) != 2 * N:
        raise ValueError("incomplete common schedule")
    labels = []
    previous_end = -1
    pairs = set()
    for i in range(0, len(slots), 2):
        a, b = slots[i:i + 2]
        if (a.pair_id != b.pair_id or a.pair_id in pairs or a.arm != "event"
                or b.arm != "non_event" or a.direction != b.direction
                or a.volatility_bucket != b.volatility_bucket):
            raise ValueError("invalid matched pair")
        pairs.add(a.pair_id)
        for slot in (a, b):
            if slot.decision_sec <= previous_end:
                raise ValueError("overlapping opportunities")
            entry = first_quote(slot.quotes, slot.decision_sec)
            exit_q = first_quote(slot.quotes, entry.receipt_sec + HOLD) if entry else None
            pnl = label(slot, cost)
            if pnl is None or exit_q is None:
                raise ValueError("unknown outcome; common cohort blocked")
            previous_end = exit_q.receipt_sec
            labels.append(pnl)
    event, control = labels[::2], labels[1::2]
    return {
        "pairs": N, "event_mean_net_bp": mean(event), "control_mean_net_bp": mean(control),
        "paired_mean_delta_bp": mean(a-b for a,b in zip(event, control)),
        "event_total_net_bp": sum(event), "control_total_net_bp": sum(control),
        "event_positive": sum(x > 0 for x in event), "control_positive": sum(x > 0 for x in control),
    }


def main():
    print(json.dumps({name: {cost_name: score(make_world(delta), cost)
                       for cost_name, cost in COSTS.items()}
                      for name, delta in (("null", 0), ("planted", 8))}, indent=2))


if __name__ == "__main__":
    main()
