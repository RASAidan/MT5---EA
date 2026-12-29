"""Reproducible synthetic counterexamples, no external data."""
from datetime import datetime, timedelta, timezone
from dataclasses import replace
import json
from .evaluator import Leg, Opportunity, evaluate


def executed(at, gross, cost, risk, cohort="BTC_synthetic"):
    return Leg(at,at+timedelta(hours=2),"long","mid",cohort,True,"executed",
               gross,cost,risk,1000.)


def skipped(at, cohort="BTC_synthetic"):
    return replace(executed(at,0,0,1,cohort), trace="verified_skip",
                   initial_risk=None, executed_notional=0.)


def incomplete(at, lower, upper, cohort="BTC_synthetic"):
    return replace(executed(at,0,0,1,cohort), trace="incomplete",
                   gross_pnl=None,cost=None,initial_risk=None,executed_notional=None,
                   sensitivity_bps=(lower,upper))


def examples():
    # Fabricated dates; no historical observations.
    a=datetime(2023,1,2,14,tzinfo=timezone.utc)
    b=a+timedelta(days=7)
    # Mean candidate R = (2-1)/2=+0.5, opportunity and actual notional
    # net bps = (20-100)/2=-40. Matched eligible control net is zero.
    positive_r_negative_notional=[
        Opportunity("A",1000,executed(a,3,1,1),executed(a,1,1,1)),
        Opportunity("B",1000,executed(b,-9,1,10),executed(b,1,1,1))]
    # Naive complete-case estimate +20 bps. Missing candidate scenario
    # [-100,-30] gives full-scheduled delta scenarios [-40,-5] bps.
    missing_reversal=[
        Opportunity("C",1000,executed(a,3,1,1),skipped(a)),
        Opportunity("D",1000,incomplete(b,-100,-30),skipped(b))]
    return positive_r_negative_notional,missing_reversal


if __name__=="__main__":
    x,y=examples()
    print(json.dumps({"positive_R_negative_bps":evaluate(x,('A','B')),
                      "missingness_reversal":evaluate(y,('C','D'))},indent=2,sort_keys=True))
