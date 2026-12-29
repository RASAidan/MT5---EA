"""Deterministic fabricated three-variant family to exercise a rejection flip."""
import random
from datetime import date,timedelta
import json
from .max_t import Scheduled,Outcome,evaluate

FAMILY=("A","B","C")
PREDECLARED_FLIP="A"


def example():
    rng=random.Random(7331)
    schedule=[]
    outcomes=[]
    start=date(2021,1,4)
    # Chosen solely to demonstrate mechanics on artificial data, not an edge.
    shifts=(0.08,0.15,-0.10)
    for w in range(26):
        d=start+timedelta(weeks=w)
        week=tuple(d.isocalendar()[:2])
        shocks=[rng.gauss(0,1.5) for _ in FAMILY]
        for j in range(2+w%5):
            key=f"W{w:02d}-O{j:02d}"
            schedule.append(Scheduled(key,week))
            for k,v in enumerate(FAMILY):
                noise=rng.gauss(0,.25)
                if (w*7+j*3+k)%11==0:
                    outcomes.append(Outcome(v,key,"verified_no_fill",0.,0.))
                else:
                    net=shocks[k]+noise+shifts[k]
                    outcomes.append(Outcome(v,key,"filled",net+.1,.1))
    return schedule,FAMILY,outcomes


if __name__=="__main__":
    print(json.dumps(evaluate(*example()),sort_keys=True,indent=2))
