# Offline broker contract specification gate

**Research only.** No broker API, price-history download, account access, native EA edit, or execution path. BTC.TEST and XAU.TEST are deliberately fictional USD linear CFDs (1 BTC/lot versus 100 troy oz/lot), not XM specifications. Their quotes, margin, costs and synthetic January 2021 schedule are invented fixtures, not estimates.

## Usage

From repository root:

```powershell
python research/broker_contract_validator.py tests/fixtures/synthetic_btc.json --entity synthetic.example.invalid --symbol BTC.TEST --account-currency USD --start 2021-01-04T00:00:00Z --end 2021-02-01T00:00:00Z --lot 0.02 --allow-synthetic
python -m unittest discover -s tests -v
```

Exit 0 means structurally valid for declared purpose, **never permission to trade**. Synthetic returns SYNTHETIC_FIXTURE_ONLY. An actual candidate requires `synthetic:false`, exact legal entity/symbol/account currency, documented bounded UTC effective interval, broker archive or documented contract source and `--evidence <local original artifact>` matching SHA-256. Return ARCHIVE_CANDIDATE only; a human reviewer still establishes source authenticity, completeness and that the document actually supports every declared value. Return BLOCKED (exit 2) for unknown/missing values, mismatches or insufficient coverage. A today's contract snapshot is not a historical archive; never relabel it. UTC ranges are half-open. Make separate snapshots for contract, margin/fee/session, and DST changes. No private account IDs, credentials or raw proprietary data in Git.

## Required evidence checklist

- Exact legal entity and exact symbol including suffix, contract type, price and underlying units; account/profit/margin currencies. MT5 calculation, trade, execution, chart, filling/order/expiration modes; tick size, digits and point; both profit/loss tick values per tick/lot **in account currency**. Tick-size vs point are different. Cross-currency tick values can vary with exchange conversion; record conversion and timestamp; exact fill-risk parity requires broker-native OrderCalcProfit/Margin, not static multiplier assumptions.
- Volume min/max/step/directional limit in lots; zero limit explicitly recorded as no published limit. Never clamp upward to min lot. Exact test lot must align to step and not exceed min/max/limit. This is a static specification check, not a portfolio/risk or free-margin calculation.
- Stops and freeze distances in points; observed spread in points from simultaneous bid/ask and quote UTC timestamp, with floating/fixed designation. A spread snapshot is not a historical spread series. Use contemporaneous broker tick spreads for replay; no silent generated-quote substitution.
- Account margin mode, initial/maintenance/hedged fields, hedge calculation rule, margin units, tier application and documented side-specific rates/formula, complete tier endpoints (last null); distinguish zero formula/fallback from a real zero assumption. Account stop-out mode and threshold; never assume a broker threshold. Actual tier transitions, order/account margin, hedging and margin conversions must be checked independently.
- Broker UTC clock mapping, weekly UTC trade windows split at midnight (Monday=0, minute 0 through 1440), holiday exceptions explicit with evidence, documented constant offset for exact interval; empty exceptions mean none documented and require source, not inference. Exception date replaces that day's normal schedule; empty windows mean closed. Session windows do not establish availability of quotes or actual fills.
- Commission and swap actual units and signs, explicit known vs documented zero from evidence. Missing fees block even if numeric placeholder is zero. Swap mode maps to declared units, documented multipliers and rollover UTC minute; multiple tiers/nonstandard commission structures are unsupported, must be blocked rather than approximated.
- Broker property calls need checked success-returning overloads before recording values. Zero can be legitimate while unavailable must be labeled unknown; do not use zero as a generic substitute. Native tester parity, data coverage, fee reconciliation and account/contract audit remain separate gates. No current account reads.

Primary MT5 references: [symbol properties](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants), [account properties](https://www.mql5.com/en/docs/constants/environment_state/accountinformation), [OrderCalcProfit](https://www.mql5.com/en/docs/trading/ordercalcprofit), [OrderCalcMargin](https://www.mql5.com/en/docs/trading/ordercalcmargin). The schema supports a limited linear CFD checklist and does not assert historical broker values, simulate fills or guarantee profit.
