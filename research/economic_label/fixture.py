"""Synthetic E007 economic outcome labels: no market data, sockets or order code.

The signal/prospective protocol is NOT approved. Timings/costs below are
mechanical QA assumptions, not actual broker terms or trade recommendations.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import (Context, Decimal, DecimalException, DivisionByZero, Inexact,
                     InvalidOperation, Overflow, Rounded, ROUND_HALF_EVEN, localcontext)
import hashlib
import json

UTC = timezone.utc
SCHEMA = "E007-M15-PROPOSED-SYNTH-V1"  # stable ID shared with ingress fixture
SYMBOL = "BTC_SYNTH_QA_ONLY"
SOURCE = "XM_SYNTHETIC_QA_ONLY"
ARMS = ("JOINT", "L1S_ONLY", "OFI_ONLY", "MATCHED_RANDOM_LONG")
GRACE = timedelta(seconds=2)
WINDOW = timedelta(minutes=15)
ENTRY_WAIT = timedelta(seconds=5)
EXIT_WAIT = timedelta(seconds=5)
HOLD = timedelta(minutes=30)
QUOTE_MAX_AGE = timedelta(seconds=2)
D = Decimal
# Synthetic contract: exact base quantities, USD/base prices, USD fees and P&L.
# Each accepted input has <=20 significant digits and a bounded exponent;
# 128 digits cover intermediate products, sums and .25 stress increments.
# Never permit ambient context or accidental rounding to affect results.
ARITH_METRIC_PRECISION = 128
ARITH_METRIC_ROUNDING = ROUND_HALF_EVEN
MIN_INPUT_EXPONENT = -29
MAX_INPUT_EXPONENT = 10


def _arithmetic_context():
    return Context(prec=ARITH_METRIC_PRECISION, rounding=ARITH_METRIC_ROUNDING,
                   Emin=-999, Emax=999, capitals=1, clamp=0, flags=[],
                   traps=[InvalidOperation, DivisionByZero, Overflow, Inexact, Rounded])


def utc(t):
    return isinstance(t, datetime) and t.tzinfo is not None and t.utcoffset() == timedelta(0)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def number(value, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("exact decimal string/int/Decimal required")
    try:
        n = D(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("invalid exact decimal") from exc
    if (not n.is_finite() or len(n.as_tuple().digits) > 20 or
            not MIN_INPUT_EXPONENT <= n.as_tuple().exponent <= MAX_INPUT_EXPONENT or
            (n and not -10 <= n.adjusted() <= 10) or n < 0 or (positive and n == 0)):
        raise ValueError("decimal out of fixture range")
    return D(0) if n == 0 else n


def opportunity_id(start):
    if (not utc(start) or start.minute % 15 or start.second or start.microsecond):
        raise ValueError("aligned UTC M15 opportunity required")
    canonical = f"{SCHEMA}|{SYMBOL}|{start.astimezone(UTC).isoformat()}"
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()[:24]


@dataclass(frozen=True)
class Opportunity:
    oid: str
    start: datetime

    @property
    def cutoff(self):
        return self.start + WINDOW + GRACE

    @property
    def latest_end(self):
        return self.cutoff + ENTRY_WAIT + HOLD + EXIT_WAIT


@dataclass(frozen=True)
class Schedule:
    frozen_at: datetime
    opportunities: tuple[Opportunity, ...]
    arms: tuple[str, ...]
    digest: str


def freeze_schedule(starts, frozen_at):
    """One fixed set of opportunities/arms, irrespective of subsequent outcomes."""
    if not utc(frozen_at):
        raise ValueError("UTC preregistration timestamp required")
    opportunities = tuple(Opportunity(opportunity_id(t), t.astimezone(UTC)) for t in starts)
    if not opportunities or frozen_at >= opportunities[0].start:
        raise ValueError("schedule must be declared before its first slot")
    for a, b in zip(opportunities, opportunities[1:]):
        if b.cutoff <= a.latest_end:
            raise ValueError("overlapping/unsorted/duplicate common opportunity windows")
    payload = {
        "schema": SCHEMA, "symbol": SYMBOL, "frozen_at": frozen_at.astimezone(UTC).isoformat(),
        "arms": ARMS, "ids": [(o.oid, o.start.isoformat()) for o in opportunities],
        "entry_wait_s": ENTRY_WAIT.total_seconds(), "exit_wait_s": EXIT_WAIT.total_seconds(),
        "hold_s": HOLD.total_seconds(),
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("ascii")).hexdigest()
    return Schedule(frozen_at, opportunities, ARMS, digest)


@dataclass(frozen=True)
class Decision:
    oid: str
    arm: str
    receipt_utc: datetime
    action: str     # ENTER / SKIP / UNKNOWN: supplied by independent synthetic arm
    evidence_id: str


@dataclass(frozen=True)
class Quote:
    quote_id: str
    seq: int
    event_utc: datetime
    receipt_utc: datetime
    bid: str
    ask: str
    symbol: str = SYMBOL
    source: str = SOURCE
    units: str = "USD_per_base"


@dataclass(frozen=True)
class Coverage:
    oid: str
    start: datetime
    end: datetime
    attested_at: datetime
    state: str       # independent synthetic COMPLETE or UNKNOWN
    evidence_id: str
    source: str = SOURCE
    synthetic: bool = True


@dataclass(frozen=True)
class NoFill:
    """Explicit *synthetic* receipt proving an attempt got zero fills/fees.

    Not a claim that real markets fill this way. Missing quote is not no-fill.
    """
    oid: str
    arm: str
    quote_id: str
    receipt_utc: datetime
    outcome: str      # VERIFIED_REJECTED / VERIFIED_UNFILLED
    evidence_id: str
    filled_quantity: str
    fee_usd: str


@dataclass(frozen=True)
class Cost:
    quantity_base: str
    entry_fee_usd: str
    exit_fee_usd: str
    state: str = "DOCUMENTED_SYNTHETIC"
    currency: str = "USD"
    evidence_id: str = "synthetic_cost_fixture"


@dataclass(frozen=True)
class Label:
    oid: str
    arm: str
    state: str
    reason: str
    net_usd: Decimal | None = None
    stressed_net_usd: Decimal | None = None
    midpoint_net_usd_diagnostic: Decimal | None = None
    entry_quote_id: str | None = None
    exit_quote_id: str | None = None
    entry_event_utc: datetime | None = None
    entry_receipt_utc: datetime | None = None
    exit_event_utc: datetime | None = None
    exit_receipt_utc: datetime | None = None
    entry_ask: Decimal | None = None
    exit_bid: Decimal | None = None
    round_trip_fees_usd: Decimal | None = None
    stressed_entry: Decimal | None = None
    stressed_exit: Decimal | None = None
    stressed_fees_usd: Decimal | None = None


@dataclass(frozen=True)
class Result:
    status: str
    labels: tuple[Label, ...]
    primary_total_usd: dict[str, Decimal] | None
    stress_total_usd: dict[str, Decimal] | None
    reason: str


def _index(rows, key, allowed):
    """Require each provided row to be unique and in frozen schedule."""
    result = {}
    for row in rows:
        k = key(row)
        if k not in allowed or k in result:
            raise ValueError("duplicate or unexpected schedule row")
        result[k] = row
    return result


def _cost_values(cost):
    if (cost.state != "DOCUMENTED_SYNTHETIC" or cost.currency != "USD" or
            not nonempty(cost.evidence_id)):
        raise ValueError("unverified fee/quantity units")
    return (number(cost.quantity_base, positive=True),
            number(cost.entry_fee_usd) + number(cost.exit_fee_usd))


def _quotes_for(op, quotes, coverage):
    """Find first exact causal entry and fixed-hold exit receipts on COMPLETE feed."""
    if (coverage is None or coverage.oid != op.oid or
            type(coverage.synthetic) is not bool or not coverage.synthetic or
            coverage.source != SOURCE or coverage.state != "COMPLETE" or
            not nonempty(coverage.evidence_id) or
            not all(map(utc, (coverage.start, coverage.end, coverage.attested_at))) or
            coverage.start != op.cutoff or coverage.end != op.latest_end or
            coverage.attested_at < coverage.end):
        raise ValueError("missing or incomplete synthetic quote coverage")
    # Preserve receipt ordering; no selecting the most favorable later quote.
    observed = []
    seen = set()
    previous = None
    for q in quotes:
        if (q.symbol != SYMBOL or q.source != SOURCE or q.units != "USD_per_base" or
                not nonempty(q.quote_id) or q.quote_id in seen or type(q.seq) is not int or
                q.seq < 0 or not utc(q.event_utc) or not utc(q.receipt_utc) or
                not coverage.start <= q.receipt_utc <= coverage.end or
                q.event_utc > q.receipt_utc or q.receipt_utc-q.event_utc > QUOTE_MAX_AGE):
            raise ValueError("malformed, duplicate or stale quote receipt")
        bid, ask = number(q.bid, positive=True), number(q.ask, positive=True)
        if ask < bid:
            raise ValueError("crossed quote")
        if previous is not None and (q.seq != previous.seq+1 or q.receipt_utc < previous.receipt_utc):
            raise ValueError("ambiguous sequence/receipt order")
        previous = q
        seen.add(q.quote_id)
        observed.append((q,bid,ask))
    entry = next((v for v in observed if op.cutoff < v[0].event_utc <= v[0].receipt_utc
                  <= op.cutoff + ENTRY_WAIT), None)
    if entry is None:
        raise ValueError("no causal entry quote; UNKNOWN not no-fill")
    exit_target = entry[0].receipt_utc+HOLD
    exit_q = next((v for v in observed if exit_target <= v[0].event_utc <=
                   v[0].receipt_utc <= exit_target + EXIT_WAIT), None)
    if exit_q is None:
        raise ValueError("no causal exit quote; UNKNOWN not zero")
    return entry, exit_q


def _unknown(op, arm, reason):
    return Label(op.oid, arm, "UNKNOWN", reason)


def _zero(op, arm, state, reason):
    return Label(op.oid, arm, state, reason, D(0), D(0), D(0))


def _no_fill_valid(proof, op, arm, entry):
    return (proof.oid == op.oid and proof.arm == arm and proof.quote_id == entry[0].quote_id and
            proof.outcome in ("VERIFIED_REJECTED","VERIFIED_UNFILLED") and
            nonempty(proof.evidence_id) and utc(proof.receipt_utc) and
            entry[0].receipt_utc <= proof.receipt_utc <= op.cutoff+ENTRY_WAIT and
            number(proof.filled_quantity) == 0 and number(proof.fee_usd) == 0)


def label(schedule, *, expected_schedule_digest, decisions, quotes_by_oid, coverage, cost,
          no_fills=()):
    """Isolate exact synthetic economics from mutable caller Decimal context."""
    with localcontext(_arithmetic_context()):
        try:
            return _label(schedule, expected_schedule_digest=expected_schedule_digest,
                          decisions=decisions, quotes_by_oid=quotes_by_oid,
                          coverage=coverage, cost=cost, no_fills=no_fills)
        except DecimalException:
            # Unexpected precision/rounding/overflow is an invalid primary result, not zero.
            return Result("PRIMARY_BLOCKED", (), None, None,
                          "synthetic arithmetic exactness bound exceeded")


def _label(schedule, *, expected_schedule_digest, decisions, quotes_by_oid, coverage, cost,
           no_fills=()):
    """Return all arm/opportunity rows and totals only if entire common cohort known.

    No arm decides market direction here. No orders, actual execution, or edge
    estimates. 'FILLED_SHADOW' is deterministic hypothetical quote-side arithmetic.
    """
    try:
        frozen = freeze_schedule((o.start for o in schedule.opportunities),schedule.frozen_at)
        if schedule != frozen or expected_schedule_digest != frozen.digest:
            raise ValueError("frozen schedule identity/digest mismatch")
    except (ValueError, TypeError, AttributeError, InvalidOperation) as exc:
        return Result("PRIMARY_BLOCKED",(),None,None,str(exc))

    try:
        keys = {(o.oid,a) for o in schedule.opportunities for a in ARMS}
        opids = {o.oid for o in schedule.opportunities}
        indexed = _index(decisions,lambda d:(d.oid,d.arm),keys)
        cov = _index(coverage,lambda c:c.oid,opids)
        proofs = _index(no_fills,lambda p:(p.oid,p.arm),keys)
        if (not isinstance(quotes_by_oid,dict) or set(quotes_by_oid)-opids or
                any(not isinstance(rows,(list,tuple)) for rows in quotes_by_oid.values())):
            raise ValueError("unexpected quote opportunity or non-materialized row sequence")
        qty, fees = _cost_values(cost)
        # Exact unique quote IDs across slots (nonoverlapping windows).
        all_ids = [q.quote_id for rows in quotes_by_oid.values() for q in rows]
        if len(all_ids) != len(set(all_ids)):
            raise ValueError("quote ID reused across input")
    except (ValueError, TypeError, AttributeError, InvalidOperation) as exc:
        rows = tuple(_unknown(o,a,str(exc)) for o in schedule.opportunities for a in ARMS)
        return Result("PRIMARY_BLOCKED",rows,None,None,str(exc))

    labels = []
    for op in schedule.opportunities:
        try:
            entry,exit_q = _quotes_for(op,quotes_by_oid.get(op.oid,()),cov.get(op.oid))
            shared_error = None
        except (ValueError,TypeError,AttributeError,InvalidOperation) as exc:
            shared_error = str(exc)
        for arm in ARMS:
            d = indexed.get((op.oid,arm))
            if shared_error:
                labels.append(_unknown(op,arm,shared_error))
                continue
            if (d is None or not utc(d.receipt_utc) or d.receipt_utc != op.cutoff or
                    d.action not in ("ENTER","SKIP") or not nonempty(d.evidence_id)):
                labels.append(_unknown(op,arm,"missing/unknown/noncausal decision evidence"))
                continue
            proof = proofs.get((op.oid,arm))
            if d.action == "SKIP":
                if proof is not None:
                    labels.append(_unknown(op,arm,"contradictory SKIP/no-fill receipt"))
                else:
                    labels.append(_zero(op,arm,"SKIP_VERIFIED_ZERO","known scheduled skip"))
                continue
            if proof is not None:
                try:
                    valid = _no_fill_valid(proof,op,arm,entry)
                except (ValueError,TypeError,InvalidOperation):
                    valid = False
                labels.append(_zero(op,arm,"NO_FILL_VERIFIED_ZERO","verified synthetic zero quantity/fees")
                              if valid else _unknown(op,arm,"invalid no-fill evidence"))
                continue

            iq, ebid, eask = entry
            oq, xbid, xask = exit_q
            emid, xmid = (ebid+eask)/2, (xbid+xask)/2
            # Round-trip fee dollars already fixed for qty. Bid/ask already embed spread.
            net = qty*(xbid-eask)-fees
            midpoint = qty*(xmid-emid)-fees  # optimism diagnostic, NEVER primary
            stress_entry = emid+(eask-ebid)+D("0.25")
            stress_exit = xmid-(xask-xbid)-D("0.25")
            stress_fees = 2*fees
            stressed = qty*(stress_exit-stress_entry)-stress_fees
            if stress_exit <= 0:
                labels.append(_unknown(op,arm,"stressed quote nonpositive"))
                continue
            labels.append(Label(
                op.oid,arm,"FILLED_SHADOW","first causal ask to fixed-hold first causal bid",
                net,stressed,midpoint,iq.quote_id,oq.quote_id,iq.event_utc,iq.receipt_utc,
                oq.event_utc,oq.receipt_utc,eask,xbid,fees,stress_entry,stress_exit,stress_fees,
            ))

    if any(row.state=="UNKNOWN" for row in labels):
        return Result("PRIMARY_BLOCKED",tuple(labels),None,None,"one or more common opportunity rows UNKNOWN")
    totals = {a:sum((x.net_usd for x in labels if x.arm==a),D(0)) for a in ARMS}
    stress_totals = {a:sum((x.stressed_net_usd for x in labels if x.arm==a),D(0)) for a in ARMS}
    return Result("SYNTHETIC_COMPLETE",tuple(labels),totals,stress_totals,
                  "synthetic mechanics only; no profitability or execution inference")
