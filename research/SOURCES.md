# References / community architecture review

## Primary sources (verify transferability)
- Wen et al. 2022, [Intraday return predictability in the cryptocurrency markets](https://doi.org/10.1016/j.najef.2022.101733): BTC intraday momentum/reversal can depend on regime. Does not prove any XM EA.
- Shen, Urquhart & Wang, [Bitcoin intraday time series momentum](https://doi.org/10.1111/fire.12290): session-level predictability, strongest in high-volatility/volume sessions; research motivation only.
- Batten et al., [Stylized facts of intraday precious metals](https://doi.org/10.1371/journal.pone.0174232): intraday behavior and liquidity depend on sessions; not directional alpha.
- Batten et al., [Does intraday technical trading have predictive power in precious metal markets?](https://doi.org/10.1016/j.intfin.2017.06.005): study candidate rules in context; no transfer to broker without costs.
- Moreira & Muir, [Volatility Managed Portfolios](https://www.nber.org/papers/w22208): motivation for volatility-aware risk sizing, not a guarantee for this asset/timeframe.
- MetaTrader official [tester preparation](https://www.metatrader5.com/en/terminal/help/algotrading/test_preparation) and [command-line startup](https://www.metatrader5.com/en/terminal/help/start_advanced/start): use credential-free isolated tester, verify true tick model.

## Community GitHub references (architectural inspiration, not proof or dependencies)
- [EA31337 classes](https://github.com/EA31337/EA31337-classes): modular MQL4/MQL5 framework; GPL-3.0, review obligations before copying or linking; do not vendor.
- [EA31337 EA-Tester](https://github.com/EA31337/EA-Tester): headless tester concept; check platform support and license before using. Do not install Docker on constrained live PC.
- [MQL5Unit](https://github.com/nschlimm/MQL5Unit), [MTUnit](https://github.com/rodrigoshaller/MTUnit): unit-test fixtures and repeatable tests; check licenses/compatibility; no unreviewed imports.
- [Joaopeuko MQL5-Python Integration](https://github.com/Joaopeuko/Mql5-Python-Integration): separation of research and broker adapter; not a live deployment template.
- [NautilusTrader](https://github.com/nautechsystems/nautilus_trader): Rust-native deterministic event engine and Python control plane (LGPL-3.0); optional offline replay reference only.
- [hftbacktest](https://github.com/nkaz001/hftbacktest): Rust/Python queue- and latency-aware replay for order-book trading, not directly compatible with broker CFD/MT5 tester. License and venue assumptions must be checked.

Do not copy code without explicit license review, and do not use README backtest claims as evidence.
