"""Offline MT5 contract manifest gate. No broker API, market data or order paths."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Expected:
    entity: str
    symbol: str
    account_currency: str


@dataclass(frozen=True)
class Result:
    status: str
    errors: tuple[str, ...]


def _number(x: Any) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, (str, int, float, Decimal)):
        raise ValueError("expected number")
    try:
        n = Decimal(str(x))
    except InvalidOperation as exc:
        raise ValueError("invalid number") from exc
    if (not n.is_finite() or len(n.as_tuple().digits) > 28 or
            (n != 0 and not -12 <= n.adjusted() <= 12)):
        raise ValueError("nonfinite number")
    return n


def _utc(x: Any) -> datetime:
    if not isinstance(x, str):
        raise ValueError("expected ISO UTC timestamp")
    t = datetime.fromisoformat(x.replace("Z", "+00:00"))
    if t.utcoffset() != timedelta(0):
        raise ValueError("UTC timezone required")
    return t


def _grid(value: Decimal, increment: Decimal) -> bool:
    return increment > 0 and value % increment == 0


def _day(x: Any) -> date:
    if not isinstance(x, str):
        raise ValueError("expected ISO date")
    return date.fromisoformat(x)


def _text(x: Any) -> bool:
    return (isinstance(x, str) and bool(x.strip()) and x.strip().lower() not in
            ("unknown", "unverified", "n/a", "na", "missing", "tbd", "todo", "not available"))


def _currency(x: Any) -> bool:
    return isinstance(x, str) and bool(re.fullmatch(r"[A-Z]{3}", x))


def _integer(x: Any, low: int, high: int) -> bool:
    return type(x) is int and low <= x <= high


def validate(
    manifest: Any,
    expected: Expected,
    start_utc: str,
    end_utc: str,
    requested_lot: str | Decimal,
    *,
    allow_synthetic: bool = False,
    evidence_sha256: str | None = None,
) -> Result:
    """Validate an explicit UTC half-open interval and one proposed *test* lot.

    ARCHIVE_CANDIDATE means structure/identity/coverage and local evidence digest
    match. It does not attest authenticity, broker behavior, or permit execution.
    A point-only observation does not establish any historical interval.
    """
    errors: list[str] = []

    def require(ok: bool, field: str) -> None:
        if not ok:
            errors.append(field)

    def mapping(parent: dict, key: str) -> dict:
        v = parent.get(key)
        if not isinstance(v, dict):
            errors.append(key + ": object required")
            return {}
        return v

    def num(parent: dict, key: str, field: str, *, positive: bool = False,
            nonnegative: bool = False) -> Decimal | None:
        try:
            n = _number(parent.get(key))
            if positive and n <= 0 or nonnegative and n < 0:
                raise ValueError("outside bounds")
            return n
        except ValueError:
            errors.append(field)
            return None

    if not isinstance(manifest, dict):
        return Result("BLOCKED", ("manifest must be an object",))

    require(manifest.get("schema_version") == 1 and type(manifest.get("schema_version")) is int,
            "schema_version must be 1")
    fixture = manifest.get("synthetic")
    require(type(fixture) is bool, "synthetic flag missing")
    require(fixture is not True or allow_synthetic, "synthetic evidence requires explicit opt-in")
    require(_text(expected.entity) and _text(expected.symbol) and _currency(expected.account_currency),
            "invalid expected identity")
    require(manifest.get("entity") == expected.entity, "broker legal entity mismatch")
    require(manifest.get("symbol") == expected.symbol, "exact symbol identifier mismatch")
    require(manifest.get("account_currency") == expected.account_currency, "account currency mismatch")
    require(_currency(manifest.get("profit_currency")), "profit currency missing/unsupported")
    require(_currency(manifest.get("margin_currency")), "margin currency missing/unsupported")
    for field in ("contract", "contract_unit", "price_unit"):
        require(_text(manifest.get(field)), field + " missing")

    provenance = mapping(manifest, "provenance")
    kind = provenance.get("kind")
    require(_text(provenance.get("source_id")), "provenance.source_id missing")
    require((fixture is True and kind == "synthetic_fixture") or
            (fixture is False and kind in ("broker_archived_export", "broker_documented_contract")),
            "provenance kind inconsistent; point-in-time or other-entity data cannot establish history")
    require(provenance.get("coverage_basis") == "documented_interval", "no documented effective interval")
    digest = provenance.get("sha256")
    require(isinstance(digest, str) and bool(re.fullmatch(r"[0-9a-f]{64}", digest)),
            "provenance SHA-256 missing/invalid")
    if fixture is False:
        require(_text(evidence_sha256) and evidence_sha256 == digest,
                "original evidence artifact digest not supplied/mismatched")
    try:
        requested_start, requested_end = _utc(start_utc), _utc(end_utc)
        effective_start = _utc(provenance.get("effective_from_utc"))
        effective_end = _utc(provenance.get("effective_to_utc"))
        observed = _utc(provenance.get("captured_at_utc"))
        require(effective_start < effective_end, "invalid effective UTC interval")
        require(effective_start <= requested_start < requested_end <= effective_end,
                "requested interval not completely covered")
        require(observed >= effective_start, "capture predates specification interval")
    except (ValueError, TypeError):
        errors.append("invalid provenance/request UTC timestamps")
        requested_start = requested_end = effective_start = effective_end = None

    spec = mapping(manifest, "spec")
    require(spec.get("calc_mode") in ("CFD", "CFDLEVERAGE"),
            "unsupported/missing MT5 calc mode (validator targets linear CFD)")
    require(spec.get("trade_mode") in ("FULL", "LONGONLY", "SHORTONLY", "CLOSEONLY", "DISABLED"),
            "trade mode missing")
    require(spec.get("execution_mode") in ("REQUEST", "INSTANT", "MARKET", "EXCHANGE"),
            "execution mode missing")
    require(spec.get("chart_mode") in ("BID", "LAST"), "chart mode missing")
    flag_sets = {
        "filling_modes": ("FOK", "IOC", "BOC", "RETURN"),
        "order_modes": ("MARKET", "LIMIT", "STOP", "STOP_LIMIT", "SL", "TP", "CLOSEBY"),
        "expiration_modes": ("GTC", "DAY", "SPECIFIED", "SPECIFIED_DAY"),
    }
    for key, allowed in flag_sets.items():
        arr = spec.get(key)
        require(isinstance(arr, list) and bool(arr) and
                all(isinstance(v, str) and v in allowed for v in arr) and
                len(arr) == len(set(arr)), key + " missing/unknown/duplicate")
    require(_integer(spec.get("digits"), 0, 12), "digits invalid")
    point = num(spec, "point", "point missing/invalid", positive=True)
    tick = num(spec, "tick_size", "tick size missing/invalid", positive=True)
    contract_size = num(spec, "contract_size", "contract size missing/invalid", positive=True)
    tick_profit = num(spec, "tick_value_profit", "tick value profit missing/invalid", positive=True)
    tick_loss = num(spec, "tick_value_loss", "tick value loss missing/invalid", positive=True)
    require(spec.get("tick_value_currency") == expected.account_currency,
            "tick value currency must be account currency")
    require(spec.get("tick_value_basis") == "per_tick_per_lot", "tick value units missing")
    if point is not None and _integer(spec.get("digits"), 0, 12):
        require(point == Decimal(10) ** -spec["digits"], "point/digits mismatch")
    if point is not None and tick is not None:
        require(_grid(tick, point), "tick size not on point grid")
    # Only a same-currency, linear, explicitly unit-labeled fixture is eligible
    # for this arithmetic check; actual cross-currency values require native parity.
    if (fixture is True and manifest.get("profit_currency") == expected.account_currency
            and all(v is not None for v in (contract_size, tick, tick_profit, tick_loss))):
        require(tick_profit == tick_loss == contract_size * tick,
                "linear same-currency fixture contract/tick-value mismatch")
    for key in ("stops_level_points", "freeze_level_points"):
        require(_integer(spec.get(key), 0, 10**12), key + " missing/invalid")

    vol = mapping(spec, "volume")
    minimum = num(vol, "min", "volume.min invalid", positive=True)
    maximum = num(vol, "max", "volume.max invalid", positive=True)
    step = num(vol, "step", "volume.step invalid", positive=True)
    limit = num(vol, "limit", "volume.limit missing/invalid", nonnegative=True)
    if all(v is not None for v in (minimum, maximum, step, limit)):
        require(minimum <= maximum and _grid(minimum, step) and _grid(maximum, step),
                "volume bounds inconsistent with step")
        require(limit == 0 or (limit >= minimum and _grid(limit, step)),
                "directional volume limit invalid")
        try:
            lot = _number(requested_lot)
            require(minimum <= lot <= maximum and _grid(lot, step), "test lot off-grid/out-of-bounds")
            require(limit == 0 or lot <= limit, "test lot exceeds directional volume limit")
        except ValueError:
            errors.append("test lot invalid")

    spread = mapping(spec, "spread")
    require(spread.get("mode") in ("fixed", "floating"), "spread mode missing")
    require(_integer(spread.get("observed_points"), 0, 10**12), "spread points missing/invalid")
    bid = num(spread, "bid", "audit bid invalid", positive=True)
    ask = num(spread, "ask", "audit ask invalid", positive=True)
    try:
        quote_time = _utc(spread.get("observed_at_utc"))
        if effective_start is not None:
            require(effective_start <= quote_time < effective_end, "audit quote outside effective interval")
    except (ValueError, TypeError):
        errors.append("audit quote UTC missing")
    if bid is not None and ask is not None and point is not None:
        require(ask >= bid, "crossed audit quote")
        if _integer(spread.get("observed_points"), 0, 10**12):
            require((ask-bid) / point == spread["observed_points"], "spread/quote arithmetic mismatch")

    margin = mapping(spec, "margin")
    require(margin.get("account_mode") in ("RETAIL_HEDGING", "RETAIL_NETTING", "EXCHANGE"),
            "account margin mode missing")
    require(margin.get("zero_basis") in ("documented_formula_or_fallback", "not_applicable"),
            "margin zero semantics missing")
    for key in ("initial_per_lot", "maintenance_per_lot", "hedged_per_lot"):
        v = num(margin, key, "margin." + key + " missing/invalid", nonnegative=True)
        if v is not None and v == 0:
            require(margin.get("zero_basis") == "documented_formula_or_fallback",
                    "zero margin value lacks documented interpretation")
    require(type(margin.get("hedged_use_larger_leg")) is bool, "hedged margin rule missing")
    require(margin.get("unit_currency") == manifest.get("margin_currency"), "margin units missing/mismatch")
    require(margin.get("tier_model") in ("flat", "tiered"), "margin tier model missing")
    require(margin.get("tier_application") in ("whole_position", "progressive"),
            "margin tier application missing")
    require(_text(margin.get("formula_source")), "margin formula/tier source missing")
    tiers = margin.get("tiers")
    require(isinstance(tiers, list) and bool(tiers), "margin tier table missing")
    if isinstance(tiers, list) and tiers:
        require(margin.get("tier_model") != "flat" or len(tiers) == 1, "flat tier table ambiguous")
        prev = Decimal(0)
        for i, tier in enumerate(tiers):
            if not isinstance(tier, dict):
                errors.append("tier malformed")
                continue
            threshold = tier.get("up_to_lots")
            if i == len(tiers)-1:
                require("up_to_lots" in tier and threshold is None, "margin tier table must have open final tier")
            else:
                q = num(tier, "up_to_lots", "margin tier threshold invalid", positive=True)
                if q is not None:
                    require(q > prev, "nonincreasing margin tier thresholds")
                    prev = q
            for name in ("buy_initial_rate", "sell_initial_rate", "buy_maintenance_rate", "sell_maintenance_rate"):
                num(tier, name, "tier." + name + " missing/invalid", nonnegative=True)
    require(margin.get("stopout_mode") in ("PERCENT", "MONEY"), "account stop-out mode missing")
    num(margin, "stopout_threshold", "account stop-out threshold missing", nonnegative=True)

    clock = mapping(manifest, "clock")
    require(_integer(clock.get("server_utc_offset_minutes"), -840, 840), "server UTC offset missing")
    require(clock.get("offset_basis") == "constant_documented_for_interval",
            "UTC/DST coverage not verified for entire interval")
    require(_text(clock.get("source_id")), "clock source missing")
    schedule = mapping(manifest, "sessions")
    require(schedule.get("basis") == "weekly_UTC_for_effective_interval",
            "session clock coverage missing")
    require(_text(schedule.get("source_id")), "sessions source missing")
    require(_text(schedule.get("exception_source_id")), "session/holiday exception source missing")
    weekly = schedule.get("weekly")
    require(isinstance(weekly, list) and bool(weekly), "weekly trade sessions missing")

    def intervals(rows: Any, weekly_mode: bool) -> None:
        if not isinstance(rows, list):
            errors.append("session windows missing")
            return
        seen: dict[int, list[tuple[int, int]]] = {}
        for row in rows:
            if not isinstance(row, dict):
                errors.append("session window malformed")
                continue
            day = row.get("weekday_utc") if weekly_mode else 0
            begin, finish = row.get("start_minute"), row.get("end_minute")
            if not (_integer(day, 0, 6) and _integer(begin, 0, 1439)
                    and _integer(finish, 1, 1440) and begin < finish):
                errors.append("session window invalid; split across UTC midnight")
                continue
            for a, b in seen.setdefault(day, []):
                require(not (begin < b and finish > a), "overlapping session windows")
            seen[day].append((begin, finish))

    intervals(weekly, True)
    exceptions = schedule.get("exceptions")
    require(isinstance(exceptions, list), "holiday exceptions missing (explicit [] permitted with source)")
    seen_dates: set[date] = set()
    if isinstance(exceptions, list):
        for exception in exceptions:
            if not isinstance(exception, dict):
                errors.append("session exception malformed")
                continue
            try:
                d = _day(exception.get("date_utc"))
                require(d not in seen_dates, "duplicate session exception")
                seen_dates.add(d)
                if effective_start is not None:
                    require(effective_start.date() <= d <= effective_end.date(),
                            "session exception outside effective interval")
            except ValueError:
                errors.append("session exception date invalid")
            # [] means closed for the entire UTC calendar day.
            intervals(exception.get("windows"), False)

    costs = mapping(manifest, "costs")
    commission = mapping(costs, "commission")
    require(commission.get("status") in ("known", "documented_zero"), "commission unknown")
    require(_text(commission.get("source_id")), "commission source missing")
    require(commission.get("units") in ("account_currency_per_lot_per_side",
                                        "percent_notional_per_side"), "commission units unknown")
    for side in ("buy", "sell"):
        v = num(commission, side, "commission." + side + " missing/invalid", nonnegative=True)
        if commission.get("status") == "documented_zero":
            require(v == 0, "documented-zero commission not zero")
    swap = mapping(costs, "swap")
    mode = swap.get("mode")
    require(swap.get("status") in ("known", "documented_zero"), "swap unknown")
    require(_text(swap.get("source_id")), "swap source missing")
    known_swap_units = {
        "DISABLED": "none", "POINTS": "points_per_lot_per_roll",
        "CURRENCY_SYMBOL": "base_currency_per_lot_per_roll",
        "CURRENCY_MARGIN": "margin_currency_per_lot_per_roll",
        "CURRENCY_DEPOSIT": "account_currency_per_lot_per_roll",
        "CURRENCY_PROFIT": "profit_currency_per_lot_per_roll",
        "INTEREST_CURRENT": "annual_percent", "INTEREST_OPEN": "annual_percent",
        "REOPEN_CURRENT": "points_reopen", "REOPEN_BID": "points_reopen",
    }
    require(isinstance(mode, str) and mode in known_swap_units and swap.get("units") == known_swap_units.get(mode),
            "swap mode/units unknown or mismatched")
    for side in ("long", "short"):
        v = num(swap, side, "swap." + side + " missing/invalid")
        if swap.get("status") == "documented_zero" or mode == "DISABLED":
            require(v == 0, "disabled/zero swap not zero")
    weights = swap.get("weekday_multipliers_utc")
    require(isinstance(weights, list) and len(weights) == 7, "seven swap weekday multipliers required")
    if isinstance(weights, list):
        for i, weight in enumerate(weights):
            num({"weight": weight}, "weight", f"swap weekday {i} multiplier invalid", nonnegative=True)
    require(_integer(swap.get("rollover_minute_utc"), 0, 1439), "swap UTC rollover minute missing")

    return Result("BLOCKED" if errors else
                  "SYNTHETIC_FIXTURE_ONLY" if fixture is True else "ARCHIVE_CANDIDATE",
                  tuple(errors))


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON field: " + key)
        obj[key] = value
    return obj


def _file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--entity", required=True)
    p.add_argument("--symbol", required=True)
    p.add_argument("--account-currency", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--lot", required=True)
    p.add_argument("--allow-synthetic", action="store_true")
    p.add_argument("--evidence", type=Path, help="original local artifact; SHA-256 only, no upload")
    a = p.parse_args(argv)
    try:
        data = json.loads(a.manifest.read_text(encoding="utf-8"), parse_float=Decimal,
                          object_pairs_hook=_unique_object)
        digest = _file_digest(a.evidence) if a.evidence else None
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "BLOCKED", "errors": [str(exc)]}))
        return 2
    result = validate(data, Expected(a.entity, a.symbol, a.account_currency),
                      a.start, a.end, a.lot, allow_synthetic=a.allow_synthetic, evidence_sha256=digest)
    print(json.dumps({"status": result.status, "errors": result.errors}))
    return 2 if result.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
