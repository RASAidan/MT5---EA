# E007 M15 ingress/causality QA (proposed, synthetic only)

Run from this independent checkout:

    python -m unittest discover -s tests -v
    python -m research.e007_ingress.example

No sockets, real exchange packets, market data, sealed data, MT5, order logic, simulated fills or profitability claims. E007 is a proposed research candidate, not frozen/approved; E005 remains owner-parked. The output PROPOSED_MATCH is a synthetic feature arithmetic state, not an executable recommendation.

## Declared mechanical fixture

- Fixed UTC half-open M15 opportunity [t,t+15m). ID = first 24 hex of SHA256(proposed schema + synthetic symbol + exact UTC M15 start). Stable across outcomes; same UTC event maps same slot; no local DST adjustment.
- Bybit all-liquidation structured records: S=Sell identifies short **position** liquidation, not execution side; v is executed size (fixture units explicitly synthetic base size; real instrument-specific units must be proved); p is bankruptcy price, not execution. Sum only Sell v in [t,t+5m); do not multiply by p or claim USD notional. Buy rows preserved but not counted.
- Local batch boundaries are preserved; two genuinely identical records within one delivered batch both count. Exact same record fingerprint across separate batches cannot prove replay vs legitimate duplicate: retain both raw batches, mark transport ambiguity and fail closed rather than deduplicate by invented ID. An all-liquidation feed has no assumed reliable source sequence/ID here. Complete bin coverage is an independent synthetic attestation, never inferred from silence/heartbeat. A complete verified empty bin is zero; missing, duplicate, gap or UNKNOWN coverage is UNKNOWN, not zero.
- Baseline = 288 preceding complete 5-minute bins, excluding first current bin; log1p(short-size sum), arithmetic mean and sample SD (n-1). Z = (log1p(current first-bin sum) - baseline mean)/SD. Zero/invalid SD yields UNKNOWN. Every baseline/first bin has its own close+2s receipt boundary (proposed stricter rule); unknown size units, wrong clocks, stale delivery >2s, connection mismatch, missing proof or ambiguous transport block inference. Source event timestamps <= locally received UTC are required. No reconstructed data.
- Coinbase OFI synthetic bins [t+5,t+10), [t+10,t+15): signed synthetic activity / total activity in [-1,+1], positive denominator; exact continuous sequence ranges and common connection required as **synthetic** attestations, not claimed real Coinbase sequence proof. Each bin has a proposed 2s freshness limit after its own close; all inputs must be visible by fixed M15 close+2s inclusive. A receipt one microsecond later is excluded. Unknown units, stale/no coverage, invalid normalization or sequence/reconnect gap block inference. Actual L2 book delta reconstruction and snapshot/resubscription handling are separate requirements.
- Proposed illustrative arithmetic: z >= 2.5 and both later OFIs > 0 means PROPOSED_MATCH; fully observed but not match means SKIP; incomplete/invalid means UNKNOWN with null feature values. No pre-cutoff result (PENDING). Final state is immutable by opportunity ID; late subsequent receipt is preserved in raw/audit/incidents, cannot mutate published result, and quarantines future decisions. Incidents available by a cutoff (or unorderable invalid receipt clock) conservatively block that computation; no automatic release/reset is provided.

## Exact example outputs

Synthetic UTC start 2023-03-26 14:00:00, cutoff 14:15:02, ID c5146841e90b9f2d96dd676f; 288 baseline values repeating 1,2,3. First batch two identical Sell v=50 and one Buy v=500, only Sell size counts.

| Example | Status | Current short size | z | OFI pair |
|---|---|---:|---:|---|
| positive | PROPOSED_MATCH | 100 | 12.4838466370 | (+0.5,+0.5) |
| negative OFI | SKIP | 100 | 12.4838466370 | (+0.5,-0.5) |
| missing baseline coverage | UNKNOWN | null | null | null |
| verified empty first bin | SKIP | 0 | -3.7192455363 | (+0.5,+0.5) |

16 synthetic unit tests cover positive/negative results, bankruptcy-price independence, legitimate same-batch multiplicity vs cross-batch ambiguity, verified zero vs unknown gap, zero variance, exact cutoff, late receipts, no mutation of final feature, pending state, future quarantine, unknown units, invalid clock, changed connection, sequence gap, OFI normalization, exact M15 boundaries and UTC/DST irrelevance.

## Limitations / evidence required next (not implemented)

Primary documentation reviewed by the desk: [Bybit all-liquidation stream](https://bybit-exchange.github.io/docs/v5/websocket/public/all-liquidation) and [Coinbase Advanced Trade WebSocket channels](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-channels). The fixture does not claim coverage completeness is observable from current Bybit message schema, real v units across contract types, reliable transport identity, sequence continuity for Coinbase channels, actual normalized OFI from book events, receive-time clock synchronization or exchange resubscription correctness. No authentic data socket, timestamp calibration, gap proof, immutable raw archive, real schema integration, throughput/load test, persistent finalization, source reconciliation, price/fill or P&L tests. Verify these first; freeze an experiment protocol separately only with owner approval. Thresholds and timing are proposed fixture assumptions, not an established signal or approved trading rule.
