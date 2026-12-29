"""Synthetic null/planted/leak controls for the all-scheduled evaluator.

No market prices, fills, trading logic, account, broker, or historical dataset.
Confidence diagnostics are mechanical checks under known fabricated worlds.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction
import hashlib
import json
import math
import random
from statistics import mean

from research.quant_audit.evaluator import Leg, Opportunity, evaluate

UTC = timezone.utc
START = datetime(2023,1,2,10,0,tzinfo=UTC)  # arbitrary synthetic weekday
SCHEMA = "E007-M15-PROPOSED-SYNTH-V1"
SYMBOL = "BTC_SYNTH_QA_ONLY"
WORLD_SEED = 20261230
DEFAULT_REPS = 96
DEFAULT_BOOT_DRAWS = 256
WORLDS = ("null", "planted", "future_leak")
NOISE = 4
COST = 1
PLANT = 2
REFERENCE_NOTIONAL = 10000.0
WINDOW = timedelta(minutes=30)
COOLDOWN = timedelta(minutes=45)


@dataclass(frozen=True)
class Slot:
    oid: str
    raw_m15: datetime
    decision: datetime
    end: datetime


@dataclass(frozen=True)
class MasterSchedule:
    frozen_before: datetime
    raw_slots: tuple[datetime, ...]
    opportunities: tuple[Slot, ...]
    digest: str


def _id(t):
    return hashlib.sha256(f"{SCHEMA}|{SYMBOL}|{t.isoformat()}".encode("ascii")).hexdigest()[:24]


def master_schedule():
    """No signal/mask/outcome argument: one fixed master cooldown for all arms."""
    raw = tuple(
        START+timedelta(weeks=w,minutes=15*k)
        for w in range(26) for k in range(3*(4+w%5))
    )
    opportunities = []
    next_allowed = raw[0]
    for t in raw:
        if t < next_allowed:
            continue
        decision = t+timedelta(minutes=15,seconds=2)
        opportunities.append(Slot(_id(t),t,decision,decision+WINDOW))
        # Fixed opportunity cadence independent of whether ANY arm would act.
        next_allowed = t+COOLDOWN
    frozen_before = START-timedelta(days=1)
    payload = {
        "frozen_before":frozen_before.isoformat(), "schema":SCHEMA, "symbol":SYMBOL,
        "raw_slots":[t.isoformat() for t in raw], "master_ids":[o.oid for o in opportunities],
        "cooldown_seconds":int(COOLDOWN.total_seconds()),"window_seconds":int(WINDOW.total_seconds()),
    }
    digest = hashlib.sha256(json.dumps(payload,sort_keys=True).encode("ascii")).hexdigest()
    return MasterSchedule(frozen_before,raw,tuple(opportunities),digest)


@dataclass(frozen=True)
class Choice:
    selected: bool
    available_utc: datetime
    provenance: str


@dataclass(frozen=True)
class Row:
    slot: Slot
    candidate: Choice
    control: Choice
    payoff_noise: int  # outcome NOT visible at decision
    outcome_available_utc: datetime


@dataclass(frozen=True)
class World:
    name: str
    rows: tuple[Row, ...]
    schedule_digest: str
    seed: int


def make_world(name, seed, schedule=None):
    if name not in WORLDS:
        raise ValueError("unknown fabricated world")
    schedule = master_schedule() if schedule is None else schedule
    # Separate deterministic PRNG streams. Their independence is stipulated by
    # the synthetic construction; never infer equivalent real-market independence.
    future = random.Random(seed ^ 0x63E71)
    a_rng = random.Random(seed ^ 0x921BF)
    b_rng = random.Random(seed ^ 0x19735)
    rows = []
    for o in schedule.opportunities:
        u = NOISE if future.getrandbits(1) else -NOISE
        a = bool(a_rng.getrandbits(1))
        b = bool(b_rng.getrandbits(1))
        if name == "future_leak":
            candidate = Choice(u>0,o.end,"FUTURE_ONLY_BAIT")
        else:
            candidate = Choice(a,o.decision,"INDEPENDENT_PREDECISION_BIT")
        control = Choice(b,o.decision,"INDEPENDENT_PREDECISION_BIT")
        rows.append(Row(o,candidate,control,u,o.end))
    return World(name,tuple(rows),schedule.digest,seed)


def exact_moments(name):
    """Enumerate the stipulated Rademacher/Bernoulli world, not sample moments."""
    if name not in WORLDS:
        raise ValueError("unknown fabricated world")
    triples = []
    effect = PLANT if name == "planted" else 0
    for u in (-NOISE,NOISE):
        for a in (0,1):
            for b in (0,1):
                c = int(u>0) if name == "future_leak" else a
                x = c*(u-COST+effect)
                y = b*(u-COST)
                triples.append((x,y,x-y))
    n = len(triples)
    ex,ey,ed = (sum(Fraction(t[i],n) for t in triples) for i in range(3))
    var = sum((Fraction(t[2])-ed)**2/n for t in triples)
    return {"candidate":ex,"control":ey,"delta":ed,"variance":var}


def validate_world(world,schedule):
    # Caller may not use a winners-only schedule or modify the master cadence.
    if (schedule != master_schedule() or world.schedule_digest != schedule.digest or
            world.name not in WORLDS or tuple(r.slot for r in world.rows)!=schedule.opportunities):
        raise ValueError("common scheduled manifest mismatch")
    for r in world.rows:
        if r.payoff_noise not in (-NOISE,NOISE) or r.outcome_available_utc != r.slot.end:
            raise ValueError("invalid fabricated outcome")
        for choice in (r.candidate,r.control):
            if (type(choice.selected) is not bool or choice.provenance!="INDEPENDENT_PREDECISION_BIT" or
                    not isinstance(choice.available_utc,datetime) or
                    choice.available_utc.tzinfo is None or
                    choice.available_utc.utcoffset()!=timedelta(0) or
                    choice.available_utc>r.slot.decision):
                raise ValueError("noncausal selector: future-only bait/late/unknown provenance")


def _leg(slot, selected, gross):
    # Reference notional $10k makes a synthetic bps value equal dollars.
    # 'executed' is terminology of the inherited evaluator, not an actual order.
    common = dict(start=slot.decision,end=slot.end,side="long",
                  volatility_bucket="synthetic_fixed",cohort="synthetic_world",eligible=True)
    if selected:
        return Leg(**common,trace="executed",gross_pnl=float(gross),cost=float(COST),
                   initial_risk=10.,executed_notional=REFERENCE_NOTIONAL)
    return Leg(**common,trace="verified_skip",gross_pnl=0.,cost=0.,executed_notional=0.)


def records_for(world,schedule):
    validate_world(world,schedule)
    effect = PLANT if world.name=="planted" else 0
    return tuple(Opportunity(
        r.slot.oid,REFERENCE_NOTIONAL,
        _leg(r.slot,r.candidate.selected,r.payoff_noise+effect),
        _leg(r.slot,r.control.selected,r.payoff_noise),
    ) for r in world.rows)


def score_world(world,schedule, bootstrap_draws=DEFAULT_BOOT_DRAWS):
    records = records_for(world,schedule) # future-only negative control fails HERE
    expected = tuple(o.oid for o in schedule.opportunities)
    return evaluate(records,expected,trials=bootstrap_draws)


def unsafe_leak_diagnostic(world):
    """Illustrate why a knowingly noncausal selector looks good if gate bypassed.

    Isolated arithmetic only, intentionally never passed to official evaluator.
    """
    if world.name!="future_leak" or not world.rows:
        raise ValueError("diagnostic expects only explicit future-only bait")
    return mean((int(r.candidate.selected)-int(r.control.selected))*(r.payoff_noise-COST)
                for r in world.rows)


def wilson95(success,total):
    if total<=0 or not 0<=success<=total:
        raise ValueError("invalid coverage count")
    z=1.959963984540054
    p=success/total
    center=(p+z*z/(2*total))/(1+z*z/total)
    half=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/(1+z*z/total)
    return [max(0.,center-half),min(1.,center+half)]


def run_controls(replications=DEFAULT_REPS,bootstrap_draws=DEFAULT_BOOT_DRAWS):
    # Bounded CPU and fixed default seeds. Other counts are test-only knobs,
    # not calibration or optimization input.
    if (type(replications) is not int or not 2<=replications<=200 or
            type(bootstrap_draws) is not int or not 2<=bootstrap_draws<=2000):
        raise ValueError("invalid synthetic replication budget")
    schedule=master_schedule()
    n=len(schedule.opportunities)
    report={
        "synthetic_only":True,"world_seed_base":WORLD_SEED,"replications":replications,
        "bootstrap_draws_per_path":bootstrap_draws,"scheduled_count":n,
        "raw_master_count":len(schedule.raw_slots),"weeks":26,
        "common_schedule_sha256":schedule.digest,"worlds":{},
    }

    for name in ("null","planted"):
        exact=exact_moments(name); target=float(exact["delta"])
        values=[];covered=0;positive_lower=0;positive_path=0;negative_path=0
        for i in range(replications):
            world=make_world(name,WORLD_SEED+i*10007,schedule)
            result=score_world(world,schedule,bootstrap_draws)
            if result["opportunities"]!=n or result["fully_observed_pairs"]!=n:
                raise ValueError("evaluator lost common scheduled opportunity")
            x=result["paired_mean_net_opportunity_bps"]
            lo,hi=result["weekly_block_bootstrap_95"]
            values.append(x)
            covered+=int(lo<=target<=hi)
            positive_lower+=int(lo>0)
            positive_path+=int(x>0)
            negative_path+=int(x<0)
        summary=report["worlds"][name]={
            "exact_candidate_bps":str(exact["candidate"]),
            "exact_control_bps":str(exact["control"]),
            "exact_scheduled_delta_bps":str(exact["delta"]),
            "exact_per_opportunity_variance_bps2":str(exact["variance"]),
            "mean_estimate_bps":mean(values),
            "bias_bps":mean(values)-target,
            "exact_mc_se_of_mean_bps":math.sqrt(float(exact["variance"])/(n*replications)),
            "positive_paths":positive_path,"negative_paths":negative_path,
            "positive_lower_bound_paths":positive_lower,
            "covered_paths":covered,"empirical_coverage":covered/replications,
            "coverage_mc_wilson_95":wilson95(covered,replications),
        }
        summary["bias_over_exact_mc_se"]=summary["bias_bps"]/summary["exact_mc_se_of_mean_bps"]

    blocked=0; naive=[]
    for i in range(replications):
        world=make_world("future_leak",WORLD_SEED+i*10007,schedule)
        try:
            score_world(world,schedule,bootstrap_draws)
        except ValueError as exc:
            if "noncausal selector" not in str(exc):
                raise
            blocked+=1
        naive.append(unsafe_leak_diagnostic(world))
    exact=exact_moments("future_leak")
    report["worlds"]["future_leak"]={
        "exact_unsafe_delta_bps":str(exact["delta"]),
        "unsafe_diagnostic_mean_bps":mean(naive),
        "unsafe_bias_bps":mean(naive)-float(exact["delta"]),
        "exact_unsafe_mc_se_bps":math.sqrt(float(exact["variance"])/(n*replications)),
        "blocked_paths":blocked,"approved_estimate":None,
        "warning":"deliberately noncausal diagnostic, never an approved result",
    }
    report["disclaimer"]="coverage diagnostics on independent synthetic worlds only, no calibration or promotion"
    return report


if __name__=="__main__":
    print(json.dumps(run_controls(),indent=2,sort_keys=True))
