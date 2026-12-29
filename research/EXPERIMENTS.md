# Experiment registry

Status vocabulary: PROPOSED / FROZEN / EXPLORE / REJECT / INCONCLUSIVE / CONFIRMED (independent). No confirmed strategy.

| ID | Hypothesis | Status | Evidence / next gate |
|---|---|---|---|
| E000 | Generic closed H1 Donchian breakout, trend filter, ATR stop/target | REJECT (proxy) | Prior public BTC practice screen negative after cost. Existing baseline source retained locally; no live signals. |
| E001 | Large H1 shock + volume spike, fade exhaustion | REJECT (BTC spot-volume proxy) | 2021–23 26,280 H1 public BTC bars; 326 non-overlapping matched events. 10bp net -0.241R, control -0.124R; 20bp net -0.368R, control -0.270R; delayed entries also negative. Exact XM tick-volume strategy untested; do not relabel result. |
| E002 | Quote compression after a temporary spread shock, fixed horizon reversal | PROPOSED / DATA BLOCKED | Requires broker bid/ask tick sequence and actual session spread; not reconstructible from OHLC. Specify persistent spread window, compression cutoff, fixed horizon, matched null before data. |
| E003 | Session impulse aligned with slow trend | REJECT (cost stress) / INCONCLUSIVE (proxy) | Frozen native implementation documented in docs/E003_NATIVE.md. Public BTC spot practice 2021-23: 59 selected, +0.08448R at 10bp but -0.02775R at 20bp; weekly interval [-0.403,+0.685]R. Below sample gate; no production risk. Gold and exact broker tester unverified. |
| E004 | ATR-compression and anchor-band mean-reversion | PROPOSED / UNSPECIFIED | Anchor, compression and holding parameters not yet frozen; exclude from performance claims until exact falsifiable design. |

E001 reference specification: lagged SMA24 true range; shock H1 range >=2.5 ATR, close in outer 20% of range and current base volume >=2x prior 24h median. Fade next bar open, target 40% shock range from shock close, stop 1 ATR beyond shock extreme, exit after 12 H1 bars; non-overlap 12h. Gap stops worse open, same-bar stop first, no unrealistically favorable fills. Proxy base volume is not broker tick volume. Full raw data and private journals stay off public GitHub. No sealed data accessed.
