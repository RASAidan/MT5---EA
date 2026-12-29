"""Synthetic E003 reference fixtures. No network, broker data or orders."""
import math
import unittest
from pathlib import Path
from dataclasses import dataclass

@dataclass
class Bar:
    t: int
    o: float
    h: float
    l: float
    c: float

def tr(b, prev):
    return max(b.h-b.l, abs(b.h-prev), abs(b.l-prev))

def signal(h, d, noon):
    if len(h) != 243 or len(d) != 21:
        return 0, "missing_history"
    for bars in (h, d):
        if any(b.l <= 0 or b.o <= 0 or b.c <= 0 or b.h < max(b.o,b.c)
               or b.l > min(b.o,b.c) for b in bars):
            return 0, "invalid_bar"
        if any(b.t <= a.t for a,b in zip(bars,bars[1:])):
            return 0, "nonmonotonic"
    if [b.t for b in h[-3:]] != [noon-3600,noon,noon+3600]:
        return 0, "missing_session_bars"
    if d[-1].t+86400 > noon:
        return 0, "unclosed_daily"
    atr_d = sum(tr(d[i],d[i-1].c) for i in range(1,21))/20
    atr_h = sum(tr(h[i],h[i-1].c) for i in range(229,243))/14
    impulse = h[242].c-h[241].o
    slow = math.log(h[240].c/h[0].c)
    if atr_d <= 0 or atr_h <= 0:
        return 0, "zero_range"
    if abs(impulse) < .25*atr_d:
        return 0, "weak_impulse"
    if impulse*slow <= 0:
        return 0, "trend_mismatch"
    return (1 if impulse>0 else -1), "qualifies"

def lots(target, step):
    return round(math.floor(target/step+1e-9)*step,8) if min(target,step)>0 else 0

def fixture(direction=1):
    noon = 50*86400+12*3600
    h=[]
    for i in range(243):
        c=100+direction*i*.01
        if i>=241: c+=direction*(i-240)*.6
        h.append(Bar(noon+(i-241)*3600,c,c+.15,c-.15,c))
    d=[Bar((29+i)*86400,100,101,99,100) for i in range(21)]
    return h,d,noon

class E003Fixtures(unittest.TestCase):
    def test_both_directions(self):
        for side in (-1,1):
            self.assertEqual(signal(*fixture(side)),(side,"qualifies"))
    def test_missing_and_duplicate(self):
        h,d,n=fixture()
        self.assertEqual(signal(h[:-1],d,n)[1],"missing_history")
        h[-1].t=h[-2].t
        self.assertEqual(signal(h,d,n)[1],"nonmonotonic")
    def test_no_lookahead(self):
        h,d,n=fixture()
        d[-1].t=n
        self.assertEqual(signal(h,d,n)[1],"unclosed_daily")
    def test_mismatch(self):
        h,d,n=fixture()
        h[-1].c=99; h[-1].l=98
        self.assertEqual(signal(h,d,n)[1],"trend_mismatch")
    def test_weak(self):
        h,d,n=fixture()
        h[-1].c=h[-2].o; h[-1].l=h[-2].o-.1
        self.assertEqual(signal(h,d,n)[1],"weak_impulse")
    def test_impulse_uses_noon_open_not_prior_close(self):
        h,d,n=fixture()
        # A noon opening gap is not part of the impulse.
        h[241].o=h[242].c; h[241].h=h[241].o+.15
        self.assertEqual(signal(h,d,n)[1],"weak_impulse")
    def test_native_ledger_resets_before_entry(self):
        source=(Path(__file__).resolve().parents[1]/"src/E003SessionImpulse.mq5").read_text()
        after_guard=source.split('if(!CanExecute(InpEnableDemoForward) || SymbolOccupied())',1)[1]
        before_order=after_guard.split('bool sent=(s.side>0)?trade.Buy',1)[0]
        for reset in ('requested_stop=stop','actual_risk=0','risk_position_id=0','actual_risk_complete=true'):
            self.assertIn(reset,before_order)
        self.assertIn('actual_risk_complete && actual_risk>0',source)
        self.assertIn('else actual_risk_complete=false;',source)
        self.assertIn(';risk_missing',source)
    def test_round_down(self):
        self.assertEqual(lots(.0199,.01),.01)
        self.assertEqual(lots(.0099,.01),0)
        self.assertEqual(lots(.02,.01),.02)

if __name__=="__main__":
    unittest.main()
