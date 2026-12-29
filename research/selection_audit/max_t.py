"""Offline synthetic one-sided common-calendar maxT QA, not trading inference."""
from dataclasses import dataclass
from datetime import date
import math
import random

SEED = 20261230
ALPHA = 0.05
MIN_WEEKS = 26


@dataclass(frozen=True)
class Scheduled:
    key: str
    week: tuple[int,int]  # ISO year/week


@dataclass(frozen=True)
class Outcome:
    variant: str
    key: str
    trace: str  # filled, verified_no_fill, incomplete
    gross_bps: float | None
    cost_bps: float | None


def finite(x):
    return isinstance(x,(int,float)) and math.isfinite(x)


def prepare(schedule, expected_variants, outcomes):
    keys={}
    for item in schedule:
        if not item.key or item.key in keys:
            raise ValueError("duplicate/invalid scheduled opportunity")
        try:
            date.fromisocalendar(*item.week,1)
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid ISO calendar week") from exc
        keys[item.key]=item.week
    variants=tuple(expected_variants)
    if not keys or len(variants)<2 or len(set(variants))!=len(variants) or not all(variants):
        raise ValueError("explicit schedule and unique family of >=2 variants required")
    weeks=sorted(set(keys.values()))
    if len(weeks)<MIN_WEEKS:
        raise ValueError("fewer than required synthetic calendar weeks")
    cells={}
    no_fill={v:0 for v in variants}
    for row in outcomes:
        cell=(row.variant,row.key)
        if row.variant not in variants or row.key not in keys or cell in cells:
            raise ValueError("duplicate or unscheduled variant/opportunity")
        if row.trace=="verified_no_fill":
            if row.gross_bps!=0 or row.cost_bps!=0:
                raise ValueError("verified no-fill requires explicit zero gross and cost")
            no_fill[row.variant]+=1
        elif row.trace=="filled":
            if not finite(row.gross_bps) or not finite(row.cost_bps) or row.cost_bps<0:
                raise ValueError("invalid or unknown filled outcome")
        else:
            raise ValueError("incomplete trace: refuse inference, no imputation")
        net=row.gross_bps-row.cost_bps
        if not math.isfinite(net):
            raise ValueError("nonfinite net opportunity bps")
        cells[cell]=net
    if len(cells)!=len(keys)*len(variants):
        raise ValueError("missing expected variant/opportunity: refuse inference")
    # All variants share exactly the same scheduled denominators and weeks.
    blocks={v:{w:[] for w in weeks} for v in variants}
    for key,w in keys.items():
        for v in variants:
            blocks[v][w].append(cells[v,key])
    summaries={v:[(len(blocks[v][w]),math.fsum(blocks[v][w])) for w in weeks] for v in variants}
    return variants,weeks,summaries,no_fill


def cluster_mean_se(blocks):
    """Opportunity-weighted ratio mean and week-cluster sandwich SE (CR1)."""
    w=len(blocks)
    n=sum(count for count,_ in blocks)
    if w<2 or n<=0 or any(count<=0 for count,_ in blocks):
        raise ValueError("insufficient clusters/opportunities")
    mean=math.fsum(total for _,total in blocks)/n
    se=math.sqrt((w/(w-1))*math.fsum((total-count*mean)**2 for count,total in blocks))/n
    if not math.isfinite(mean) or not math.isfinite(se) or se<=1e-12*max(1,abs(mean)):
        raise ValueError("zero/undefined cluster SE: refuse studentized inference")
    return mean,se


def upper_quantile(values,p):
    if not values or not 0<p<1:
        raise ValueError("invalid quantile")
    ordered=sorted(values)
    return ordered[math.ceil(p*len(ordered))-1]


def one_sided_max(t_values):
    return max(t_values) # explicitly not abs(max), nor max(abs(t))


def evaluate(schedule,expected_variants,outcomes,*,replications=3000,seed=SEED,alpha=ALPHA):
    if type(replications) is not int or replications<100 or not 0<alpha<1:
        raise ValueError("invalid bootstrap protocol")
    variants,weeks,blocks,no_fill=prepare(schedule,expected_variants,outcomes)
    original={v:cluster_mean_se(blocks[v]) for v in variants}
    rng=random.Random(seed)
    t={v:[] for v in variants}
    max_t=[]
    for _ in range(replications):
        # One common calendar draw for the entire frozen family.
        draw=[rng.randrange(len(weeks)) for __ in weeks]
        this_t=[]
        for v in variants:
            try:
                bm,bs=cluster_mean_se([blocks[v][i] for i in draw])
            except ValueError as exc:
                raise ValueError("zero/undefined bootstrap SE: refuse whole family") from exc
            value=(bm-original[v][0])/bs
            if not math.isfinite(value):
                raise ValueError("nonfinite studentized statistic")
            t[v].append(value)
            this_t.append(value)
        max_t.append(one_sided_max(this_t))
    q_family=upper_quantile(max_t,1-alpha)
    result={}
    for v in variants:
        m,se=original[v]
        q_naive=upper_quantile(t[v],1-alpha)
        result[v]={"mean_net_opportunity_bps":m,"cluster_se_bps":se,
                   "naive_critical_t":q_naive,"family_critical_t":q_family,
                   "naive_one_sided_lower_bps":m-q_naive*se,
                   "family_one_sided_lower_bps":m-q_family*se,
                   "verified_no_fill":no_fill[v]}
    return {"mechanics_only":True,"promotion_allowed":False,"weeks":len(weeks),
            "scheduled_opportunities":sum(n for n,_ in blocks[variants[0]]),
            "weekly_opportunity_counts":[n for n,_ in blocks[variants[0]]],
            "family":list(variants),"alpha_one_sided":alpha,"seed":seed,
            "replications":replications,"family_critical_t":q_family,
            "variants":result,
            "warning":"Synthetic bootstrap mechanics only; not calibrated small-cluster or market inference."}
