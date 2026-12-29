"""Pure synthetic broker ownership/quarantine model. No trading API or orders.

The origin/request fields stand for independently correlated evidence, not
facts guaranteed by MT5 magic/comment. A missing provenance field is unknown.
"""
from dataclasses import dataclass, field
from enum import Enum


class Decision(Enum):
    READY = "preflight_ready_not_atomic"
    QUARANTINE = "quarantine_no_entry_no_automatic_close"
    OCCUPIED = "own_position_or_order_no_new_entry"


@dataclass(frozen=True)
class Evidence:
    record_id: str
    position_id: str
    symbol: str
    magic: int
    origin_instance: str | None
    request_id: str | None


@dataclass(frozen=True)
class Snapshot:
    sequence: int
    account_mode: str
    dedicated_demo: bool
    terminal_count: int | None
    instance_count: int | None
    positions: tuple[Evidence, ...] = ()
    orders: tuple[Evidence, ...] = ()
    deals: tuple[Evidence, ...] = ()
    complete: bool = True
    reconciled: bool = True
    pending_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ManualReview:
    snapshot_sequence: int
    reviewed_foreign_deal_ids: frozenset[str]
    operator_confirmed: bool


@dataclass
class QuarantineStore:
    """Durable state would need verified storage in a real implementation.

    Shared Python object only models persistence across a synthetic restart.
    It is NOT a cross-terminal mutex and cannot make broker entry atomic.
    """
    latched: bool = False
    latched_sequence: int = -1
    last_sequence: int = -1
    reasons: set[str] = field(default_factory=set)
    reviewed_foreign_deals: set[str] = field(default_factory=set)
    observed_deals: dict[str,Evidence] = field(default_factory=dict)
    conflicted_deal_ids: set[str] = field(default_factory=set)


@dataclass
class OwnershipAuditor:
    owner_instance: str
    symbol: str
    magic: int
    known_requests: frozenset[str]
    store: QuarantineStore

    def own(self, item: Evidence):
        return (bool(item.record_id) and bool(item.position_id) and
                item.symbol == self.symbol and item.magic == self.magic and
                item.origin_instance == self.owner_instance and
                item.request_id is not None and item.request_id in self.known_requests)

    def _facts(self, snapshot: Snapshot):
        reasons = set()
        foreign_ids = set()
        if snapshot.account_mode != "demo" or not snapshot.dedicated_demo:
            reasons.add("not_dedicated_demo")
        if snapshot.terminal_count != 1 or snapshot.instance_count != 1:
            reasons.add("topology_not_exclusive_or_unknown")
        if not snapshot.complete or not snapshot.reconciled or snapshot.pending_ids:
            reasons.add("unresolved_broker_state")
        if snapshot.sequence <= self.store.last_sequence:
            reasons.add("stale_snapshot")
        for item in snapshot.positions + snapshot.orders:
            if not self.own(item):
                reasons.add("foreign_or_unattributed_active_record")
        seen = dict(self.store.observed_deals)
        for item in snapshot.deals:
            if not item.record_id:
                reasons.add("missing_deal_id")
                continue
            if item.record_id in seen and seen[item.record_id] != item:
                reasons.add("conflicting_deal_id")
                self.store.conflicted_deal_ids.add(item.record_id)
            else:
                seen[item.record_id] = item
            if not self.own(item):
                foreign_ids.add(item.record_id)
        # A conflicting deal is not cured by disappearing from a later view.
        # Independent authoritative history resolution is outside this model.
        if self.store.conflicted_deal_ids:
            reasons.add("conflicting_deal_id")
        # Previously seen foreign deals must stay reviewed, even if absent
        # from a later bounded history response.
        foreign_ids.update(k for k,v in seen.items() if not self.own(v))
        return reasons, foreign_ids, seen

    def _latch(self, sequence, reasons):
        self.store.latched = True
        self.store.latched_sequence = max(self.store.latched_sequence,sequence)
        self.store.reasons.update(reasons)

    def preflight(self, snapshot: Snapshot):
        reasons, foreign_ids, seen = self._facts(snapshot)
        if foreign_ids-self.store.reviewed_foreign_deals:
            reasons.add("unreviewed_foreign_or_unattributed_deal")
        self.store.last_sequence = max(self.store.last_sequence,snapshot.sequence)
        self.store.observed_deals = seen
        if reasons:
            self._latch(snapshot.sequence,reasons)
        if self.store.latched:
            return Decision.QUARANTINE
        if snapshot.positions or snapshot.orders:
            return Decision.OCCUPIED
        return Decision.READY

    def manual_release(self, snapshot: Snapshot, review: ManualReview):
        """Fresh broker-reconciled flat state plus review; no order/close action."""
        reasons, foreign_ids, seen = self._facts(snapshot)
        if not self.store.latched:
            return False
        if (not review.operator_confirmed or review.snapshot_sequence != snapshot.sequence
                or snapshot.sequence <= self.store.latched_sequence
                or snapshot.positions or snapshot.orders
                or not foreign_ids.issubset(review.reviewed_foreign_deal_ids)):
            reasons.add("release_review_or_flat_state_missing")
        self.store.last_sequence = max(self.store.last_sequence,snapshot.sequence)
        self.store.observed_deals = seen
        if reasons:
            self._latch(snapshot.sequence,reasons)
            return False
        self.store.reviewed_foreign_deals.update(foreign_ids)
        self.store.latched=False
        self.store.reasons.clear()
        return True


class SyntheticRace:
    """Demonstration of stale check-then-act receipts, not trading code."""
    def __init__(self):
        self.sequence = 0
        self.synthetic_records = []

    def check(self):
        # Mutable broker truth may change between observation and receipt.
        self.sequence += 1
        return self.sequence, not self.synthetic_records

    def inject_external_record(self, item):
        self.synthetic_records.append(item)

    def simulate_receipt_from_stale_check(self, preflight_clear, item):
        # Models why broker-side atomic exclusivity is NOT established.
        if preflight_clear:
            self.synthetic_records.append(item)
            return True
        return False
