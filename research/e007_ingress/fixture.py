"""Synthetic E007 M15 ingress/causality QA; no socket, market data or orders."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import math
from statistics import mean, stdev

UTC=timezone.utc
FIVE=timedelta(minutes=5)
FIFTEEN=3*FIVE
GRACE=timedelta(seconds=2)
BASELINE=288
SCHEMA="E007-M15-PROPOSED-SYNTH-V1"
SYMBOL="BTC_SYNTH_QA_ONLY"
UNIT="synthetic_base_size"


def utc(t):
    return isinstance(t,datetime) and t.tzinfo is not None and t.utcoffset()==timedelta(0)


def floor_m15(t):
    if not utc(t):
        raise ValueError("UTC clock required")
    return t.replace(minute=t.minute//15*15,second=0,microsecond=0)


def opportunity_id(event_utc):
    start=floor_m15(event_utc)
    key=f"{SCHEMA}|{SYMBOL}|{start.isoformat()}"
    return hashlib.sha256(key.encode("ascii")).hexdigest()[:24]


def positive_decimal(value):
    try:
        v=Decimal(value)
        return v if v.is_finite() and v>0 else None
    except (InvalidOperation,TypeError,ValueError):
        return None


@dataclass(frozen=True)
class Liquidation:
    event_utc: datetime
    S: str  # Bybit position side; Sell means short position liquidation
    v: str  # synthetic verified base-size units, not USD notional
    p: str  # bankruptcy price, NOT execution price; intentionally not used


@dataclass(frozen=True)
class Batch:
    receipt_utc: datetime
    connection: str
    unit: str
    records: tuple[Liquidation,...]


@dataclass(frozen=True)
class Coverage:
    start: datetime
    end: datetime
    receipt_utc: datetime
    connection: str
    state: str  # COMPLETE is independent synthetic continuity attestation


@dataclass(frozen=True)
class OFIBin:
    start: datetime
    end: datetime
    receipt_utc: datetime
    connection: str
    sequence_first: int
    sequence_last: int
    continuous: bool
    unit: str
    signed_activity: float
    total_activity: float


@dataclass(frozen=True)
class Feature:
    opportunity_id: str
    start: datetime
    cutoff: datetime
    status: str
    reason: str
    short_size: float | None=None
    z: float | None=None
    ofi: tuple[float,float] | None=None
    short_records: int | None=None


class Ingress:
    def __init__(self):
        self.batches=[]
        self.coverage=[]
        self.ofi=[]
        self.incidents=[]  # (receipt UTC or None, reason)
        self.finalized={}
        self.fingerprints={}
        self.late_audit=[]

    def incident(self,receipt,reason):
        self.incidents.append((receipt if utc(receipt) else None,reason))

    def late_for_published(self,event,receipt,source):
        if not utc(event) or not utc(receipt):
            return
        for start,feature in self.finalized.items():
            if source=="liquidation":
                relevant=start-BASELINE*FIVE <= event < start+FIVE
            else:
                relevant=start+FIVE <= event < start+FIFTEEN
            if relevant:
                self.late_audit.append((feature.opportunity_id,source,event,receipt))
                self.incident(receipt,"late_after_finalize")

    def add_batch(self,batch):
        self.batches.append(batch)  # preserve raw batch and every row including duplicates
        if not utc(batch.receipt_utc) or not batch.connection:
            self.incident(batch.receipt_utc,"invalid_clock_or_connection")
            return
        if batch.unit!=UNIT:
            self.incident(batch.receipt_utc,"unknown_size_units")
        current=set()
        for r in batch.records:
            self.late_for_published(r.event_utc,batch.receipt_utc,"liquidation")
            if not utc(r.event_utc) or r.event_utc>batch.receipt_utc:
                self.incident(batch.receipt_utc,"invalid_event_receive_clock")
                continue
            if batch.receipt_utc-r.event_utc>GRACE:
                self.incident(batch.receipt_utc,"stale_liquidation")
            if r.S not in ("Sell","Buy") or positive_decimal(r.v) is None:
                self.incident(batch.receipt_utc,"invalid_liquidation_record")
            fp=(r.event_utc,r.S,r.v,r.p)
            # Identical rows inside ONE batch are retained as genuine multiplicity.
            # Across separate batches, no exchange ID proves duplicate or genuine.
            if fp in self.fingerprints:
                self.incident(batch.receipt_utc,"transport_duplicate_ambiguity")
            current.add(fp)
        for fp in current:
            self.fingerprints[fp]=batch.receipt_utc

    def add_coverage(self,c):
        self.coverage.append(c)
        self.late_for_published(c.start,c.receipt_utc,"liquidation")
        if (not all(map(utc,(c.start,c.end,c.receipt_utc))) or not c.connection
                or c.end-c.start!=FIVE or c.start.minute%5!=0
                or c.start.second or c.start.microsecond or c.receipt_utc<c.end):
            self.incident(c.receipt_utc,"invalid_coverage_clock_or_connection")

    def add_ofi(self,b):
        self.ofi.append(b)
        self.late_for_published(b.start,b.receipt_utc,"ofi")
        if (not all(map(utc,(b.start,b.end,b.receipt_utc))) or not b.connection
                or b.end-b.start!=FIVE or b.start.minute%5!=0
                or b.start.second or b.start.microsecond or b.receipt_utc<b.end):
            self.incident(b.receipt_utc,"invalid_ofi_clock_or_connection")
        if b.unit!=UNIT:
            self.incident(b.receipt_utc,"unknown_ofi_units")
        if (type(b.sequence_first) is not int or type(b.sequence_last) is not int
                or b.sequence_first<0 or b.sequence_last<b.sequence_first or not b.continuous):
            self.incident(b.receipt_utc,"ofi_continuity_unknown")
        if (not all(isinstance(x,(float,int)) and math.isfinite(x)
                    for x in (b.signed_activity,b.total_activity))
                or b.total_activity<=0 or abs(b.signed_activity)>b.total_activity):
            self.incident(b.receipt_utc,"invalid_ofi_normalization")

    def _liquidation_bin(self,start,asof):
        end=start+FIVE
        boundary=end+GRACE
        # Each prior/first bin is sealed at its own close+2s.
        available=[c for c in self.coverage if c.start==start and utc(c.receipt_utc)
                   and c.receipt_utc<=asof]
        timely=[c for c in available if c.receipt_utc<=boundary]
        if len(timely)!=1 or len(available)!=1 or timely[0].state!="COMPLETE":
            raise ValueError("missing_ambiguous_or_unknown_coverage")
        c=timely[0]
        if c.end!=end:
            raise ValueError("coverage_range_mismatch")
        total=Decimal(0)
        count=0
        for batch in self.batches:
            if not utc(batch.receipt_utc) or batch.receipt_utc>asof:
                continue
            for r in batch.records:
                if not utc(r.event_utc) or not start<=r.event_utc<end:
                    continue
                if batch.receipt_utc>boundary:
                    raise ValueError("late_liquidation_bin_receipt")
                if batch.connection!=c.connection or batch.unit!=UNIT:
                    raise ValueError("liquidation_connection_or_unit_mismatch")
                if r.S=="Sell":
                    value=positive_decimal(r.v)
                    if value is None:
                        raise ValueError("invalid_liquidation_size")
                    total+=value
                    count+=1
        v=float(total)
        if not math.isfinite(v):
            raise ValueError("nonfinite_liquidation_sum")
        return v,count,c.connection

    def _ofi_pair(self,start,cutoff):
        bins=[]
        for t in (start+FIVE,start+2*FIVE):
            found=[b for b in self.ofi if b.start==t and utc(b.receipt_utc)
                   and b.receipt_utc<=cutoff]
            if len(found)!=1:
                raise ValueError("missing_or_duplicate_ofi")
            b=found[0]
            if (b.end!=t+FIVE or not b.continuous or b.unit!=UNIT
                    or b.receipt_utc>b.end+GRACE):
                raise ValueError("stale_or_invalid_ofi")
            bins.append(b)
        a,b=bins
        if a.connection!=b.connection or b.sequence_first!=a.sequence_last+1:
            raise ValueError("ofi_sequence_or_connection_gap")
        return (a.signed_activity/a.total_activity,b.signed_activity/b.total_activity)

    def finalize(self,start,now):
        if not utc(start) or floor_m15(start)!=start or not utc(now):
            raise ValueError("aligned UTC M15 start and UTC as-of required")
        cutoff=start+FIFTEEN+GRACE
        oid=opportunity_id(start)
        if start in self.finalized:
            return self.finalized[start]
        if now<cutoff:
            return Feature(oid,start,cutoff,"PENDING","before_fixed_cutoff")
        # Later observations never modify an already-finalized feature.
        bad=sorted({reason for receipt,reason in self.incidents
                    if receipt is None or receipt<=cutoff})
        try:
            if bad:
                raise ValueError(";".join(bad))
            history=[self._liquidation_bin(start-i*FIVE,cutoff)
                     for i in range(BASELINE,0,-1)]
            target,n,target_connection=self._liquidation_bin(start,cutoff)
            if {c for _,_,c in history}!={target_connection}:
                raise ValueError("baseline_connection_discontinuity")
            logged=[math.log1p(v) for v,_,_ in history]
            sd=stdev(logged)
            if not math.isfinite(sd) or sd<=1e-12:
                raise ValueError("zero_or_invalid_baseline_sd")
            z=(math.log1p(target)-mean(logged))/sd
            pair=self._ofi_pair(start,cutoff)
            # Illustrative proposed rule only, never an execution signal.
            ok=z>=2.5 and pair[0]>0 and pair[1]>0
            result=Feature(oid,start,cutoff,"PROPOSED_MATCH" if ok else "SKIP",
                           "synthetic_rule_match" if ok else "complete_but_no_match",target,z,pair,n)
        except (ValueError,OverflowError,ZeroDivisionError) as exc:
            result=Feature(oid,start,cutoff,"UNKNOWN",str(exc))
        self.finalized[start]=result
        return result
