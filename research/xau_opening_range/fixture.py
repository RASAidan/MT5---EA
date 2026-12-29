"""Synthetic XAU fixed-UTC opening-range continuation QA; no market input."""
from dataclasses import dataclass
from datetime import date,datetime,timedelta,timezone
from statistics import median,mean
import math
import random
import json

UTC=timezone.utc
SEED=20261230
NULL_SEED=131500
WEEKS=52
WARMUP=20
TRIALS=2000
COSTS=(2,5,10) # hypothetical round-trip bps, not broker quotes


@dataclass(frozen=True)
class Bar:
    start: datetime
    op: float
    hi: float
    lo: float
    cl: float


@dataclass(frozen=True)
class Session:
    day: date
    bars: tuple[Bar,...]


@dataclass(frozen=True)
class Slot:
    day: date
    bucket: str
    side: int  # 0=no signal; still an eligible null slot
    forward_bps: float # unsigned long return, next-open to fixed exit


def valid_session(s):
    if len(s.bars)!=7:
        return False
    start=datetime(s.day.year,s.day.month,s.day.day,13,tzinfo=UTC)
    for i,b in enumerate(s.bars):
        if b.start!=start+timedelta(minutes=15*i) or b.start.tzinfo is None or b.start.utcoffset()!=timedelta(0):
            return False
        if (not all(math.isfinite(x) and x>0 for x in (b.op,b.hi,b.lo,b.cl))
                or b.lo>min(b.op,b.cl) or b.hi<max(b.op,b.cl)):
            return False
    return True


def signal(opening_bars):
    """Only the first two range bars + third completed signal bar are accepted."""
    if len(opening_bars)!=3:
        raise ValueError("signal requires exactly three completed M15 bars")
    high=max(b.hi for b in opening_bars[:2])
    low=min(b.lo for b in opening_bars[:2])
    close=opening_bars[2].cl
    return 1 if close>high else (-1 if close<low else 0)


def width_bps(bars):
    return 10000*(max(b.hi for b in bars[:2])-min(b.lo for b in bars[:2]))/bars[0].op


def synthetic_sessions(*,engineered=False,seed=SEED):
    rng=random.Random(seed)
    sessions=[]
    first=date(2021,1,4)
    for w in range(WEEKS):
        for weekday in range(5):
            day=first+timedelta(days=7*w+weekday)
            start=datetime(day.year,day.month,day.day,13,tzinfo=UTC)
            volatility=rng.choice((4.,8.,12.))
            px=1000.0 # arbitrary synthetic anchor, not historical XAU
            bars=[]
            side=0
            for i in range(7):
                change=rng.gauss(0,volatility)
                # Deliberately engineered post-signal drift in POSITIVE CONTROL ONLY.
                if engineered and i>=3:
                    change+=side*3.0
                cl=px*math.exp(change/10000)
                hi=max(px,cl)*(1+rng.uniform(.1,.5)*volatility/10000)
                lo=min(px,cl)*(1-rng.uniform(.1,.5)*volatility/10000)
                bars.append(Bar(start+timedelta(minutes=15*i),px,hi,lo,cl))
                px=cl
                if i==2:
                    side=signal(bars)
            sessions.append(Session(day,tuple(bars)))
    return sessions


def slots(sessions):
    """All eligible scheduled slots, including no-signal opportunities."""
    history=[]
    result=[]
    previous=None
    for s in sessions:
        if not valid_session(s) or (previous is not None and s.day<=previous):
            raise ValueError("invalid, missing or nonmonotonic session; no imputation")
        previous=s.day
        width=width_bps(s.bars)
        if len(history)>=WARMUP:
            bucket="high" if width>=median(history[-WARMUP:]) else "low"
            direction=signal(s.bars[:3]) # third closes 13:45 UTC
            entry=s.bars[3].op # next open, no same-bar fill
            exit_price=s.bars[6].cl # fixed exit 14:45 UTC
            result.append(Slot(s.day,bucket,direction,10000*(exit_price-entry)/entry))
        history.append(width)
    return result


def matched_draw(group,sides,rng):
    """One auditable draw: unique eligible slots, matched volatility/side counts."""
    pairs=[]
    for bucket in ("low","high"):
        selected=rng.sample(group[bucket],len(sides[bucket]))
        directions=sides[bucket][:]
        rng.shuffle(directions)
        pairs.extend(zip(selected,directions))
    return pairs


def matched_null(all_slots,signal_slots,*,seed=NULL_SEED,trials=TRIALS):
    """Random eligible same-time/vol bucket, preserving exact side counts."""
    group={b:[s for s in all_slots if s.bucket==b] for b in ("low","high")}
    sides={b:[s.side for s in signal_slots if s.bucket==b] for b in ("low","high")}
    rng=random.Random(seed)
    return [mean(d*s.forward_bps for s,d in matched_draw(group,sides,rng)) for _ in range(trials)]


def quantile(xs,p):
    ordered=sorted(xs)
    return ordered[math.ceil(p*len(ordered))-1]


def evaluate(sessions):
    # Fixture manifest must have exactly 52*5 chronological artificial slots.
    expected=[date(2021,1,4)+timedelta(days=7*w+d) for w in range(WEEKS) for d in range(5)]
    if [s.day for s in sessions]!=expected:
        raise ValueError("synthetic schedule missing/extra/reordered; refuse evaluation")
    all_slots=slots(sessions)
    selected=[s for s in all_slots if s.side]
    if not selected:
        raise ValueError("no breakout opportunities; no estimate")
    returns=[s.side*s.forward_bps for s in selected]
    benchmark=matched_null(all_slots,selected)
    gross=mean(returns)
    report={}
    for cost in COSTS:
        net=gross-cost
        null=[v-cost for v in benchmark]
        report[str(cost)]={"candidate_mean_net_bps_per_signal":net,
                           "candidate_mean_net_bps_per_scheduled_slot":net*len(selected)/len(all_slots),
                           "matched_null_mean_net_bps_per_signal":mean(null),
                           "matched_null_5_95_bps_per_signal":[quantile(null,.05),quantile(null,.95)],
                           "candidate_minus_null_mean_bps":net-mean(null),
                           "null_tail_fraction_mechanical_not_pvalue":(1+sum(v>=net for v in null))/(1+len(null))}
    return {"synthetic_only":True,"promotion_allowed":False,"seed":SEED,"null_seed":NULL_SEED,
            "null_draws":TRIALS,"eligible_scheduled_slots":len(all_slots),"signals":len(selected),
            "verified_no_signal_slots":len(all_slots)-len(selected),
            "signal_counts":{b:{"long":sum(s.bucket==b and s.side==1 for s in selected),
                                 "short":sum(s.bucket==b and s.side==-1 for s in selected)}
                             for b in ("low","high")},
            "candidate_mean_gross_bps_per_signal":gross,"cost_sensitivity_bps":report,
            "warning":"Fabricated QA only; engineered control is not evidence or a valid market p-value."}


if __name__=="__main__":
    print(json.dumps({"no_predictable_drift_fixture":evaluate(synthetic_sessions()),
                      "engineered_positive_control":evaluate(synthetic_sessions(engineered=True))},
                     indent=2,sort_keys=True))
