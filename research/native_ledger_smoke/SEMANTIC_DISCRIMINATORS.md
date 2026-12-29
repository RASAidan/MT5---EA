# Independent synthetic semantic discriminator coverage

Base: f1e3bb98f3a8df059b0c0a0ccf7f100b4d5aac43. This addition is a Python reference test only, not a native tester result. No existing ledger rows, expected_ledger.txt, MQL source, formula, strategy threshold, or trading behavior are changed.

Independent in-memory mutation analysis of reference.py on Python 3.13.12: all four one-line altered semantics produce the same original 15-row ledger. Separate discriminator tests S16-S19 expose them:

| case | intended result | mutated result |
|---|---|---|
| S16 noon open != close | weak_impulse, 700 | qualifies, 1000 (close-based impulse) |
| S17 prior daily open != close | qualifies, daily ATR4000 | weak_impulse, daily ATR4400 (previous-open TR) |
| S18 preceding hourly open != close, completed window flat | zero_range | weak_impulse (previous-open TR) |
| S19 nonzero TR only on final completed hourly bar | qualifies | zero_range (window shifted one bar left) |

Run from worktree root: python -B -m unittest discover -s tests -v.

## Separate unverified-native numeric discrepancy

On Python 3.13.12, sum of twenty terms 4/20 returns 4.0, while a sequential binary64 addition loop (emulating the source ordering of the MQL daily ATR accumulation) returns 4.000000000000001. The strict threshold 0.25*ATR is then 1.0000000000000002; an exact 1.0 impulse would fall below it. This is an emulator discrepancy, not a native runtime finding. Do not modify formula or existing exact-equality ledger without independent native verification and lead review; record compiler/runtime contract and actual observed bits, then resolve a versioned deterministic arithmetic policy if required. These new cases avoid relying on an equality boundary for the expected intended status.

No native compile/run, market data, terminal, account, order, historical or holdout access.
