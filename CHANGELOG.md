# Changelog

All notable changes to Bybit-Predict are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [4.1.8] - 2026-12-30

### Changed

- The risk notices in CLI, Discord and backtest reports use plainer wording ([#81]).

### Fixed

- Backtest equity and the SMA directional baseline stop at zero when a short loses more than 100% in one candle. Before, equity became negative and the next loss turned it positive again. Reports without such a trade do not change.

## [4.1.7] - 2026-11-15

Documentation-only release; the package code is the same as 4.1.6.

### Fixed

- Corrected inaccurate documentation, including the Sharpe ratio's risk-free-rate wording, the SMA baseline description, a backtest manifest example, and outdated PyPI publishing steps ([#73]).
- README links now use full GitHub URLs, so they work on the PyPI project page ([#73]).

### Changed

- Rewrote the English and 正體中文 documentation in plainer language, removed repeated disclaimers, and moved backtest details from the READMEs to `docs/backtesting.md` ([#73]).

## [4.1.6] - 2026-10-11

### Fixed

- Linear-contract short returns now use the entry-notional denominator, matching long returns and correcting strategy equity and the SMA directional baseline; reports declare the model and its inverse-contract limitation ([#64]).
- Maximum drawdown now includes starting normalized equity of 1.0, capturing first-trade losses without changing public equity-curve points, other metrics, or trade counts ([#65]).
- Live CLI and Discord analysis now use completed candles, with an injectable UTC snapshot, shared calendar-aware interval calculations, and at most one older K-line page to complete the requested window, including 1,000-candle requests ([#66]).

### Upgrade notes

- Recalculate backtest reports produced by older versions using the same preserved CSV/manifest, analysis window, fees, and slippage to compare corrected short returns and drawdown; keep the original datasets and reports for comparison.
- CLI `--limit` and Discord `candles` now count completed candles. Active candles are excluded, and insufficient completed history raises an explicit error instead of producing a shorter analysis window.

## [4.1.5] - 2026-09-16

### Added

- Persisted backtest datasets now include a validated CSV sidecar manifest with
  provenance metadata and a content hash, and replay rejects missing,
  mismatched, malformed, or tampered pairs ([#47]).
- Backtest execution now rejects candle interval gaps before strategy analysis
  ([#48]).

### Changed

- Transient Bybit V5 API errors now use typed, bounded retries while preserving
  the original response code and message ([#49]).
- The 10/20 SMA direction baseline now uses fixed-size rolling windows with
  linear-time computation and unchanged execution semantics ([#51]).
- Backtest output and documentation identify `directional_accuracy` as
  close-to-close, including the distinction between directional correctness and
  open-to-close trade profitability across gaps ([#52]).
- CI enforces an 80% total coverage floor and treats Pyright missing imports as
  errors; `main` is protected by pull-request and required-check rules ([#53],
  [#54]).

### Fixed

- Candle validation now rejects non-finite and non-positive OHLC values and
  non-finite or negative volume ([#50]).

## [4.1.4] - 2026-08-12

### Fixed

- Ship the exact standard GNU General Public License version 2 text in source
  and wheel distributions, allowing GitHub to identify the repository license
  as GPL-2.0.

## [4.1.3] - 2026-08-12

### Fixed

- Restored the complete official GNU General Public License version 2 text in
  the distributed `LICENSE` file.

### Changed

- Updated GitHub Actions artifact dependencies and the development Twine
  requirement used by CI.
- Pin build metadata to Core Metadata 2.4 until release-validation tooling
  supports 2.5.

## [4.1.2] - 2026-08-09

### Fixed

- Corrected released-version labels in the English and 正體中文 README files.
- Replaced stale future-release references in release and legacy migration
  documentation.

### Changed

- PyPI metadata now describes the reproducible backtesting toolkit and includes
  matching discovery keywords.
- Labeled the Chinese documentation as 正體中文.
- CLI help now names both market analysis and reproducible backtesting.

## [4.1.1] - 2026-08-09

### Added

- PyPI distribution metadata, package-artifact verification, and a Trusted
  Publishing workflow for future releases.

### Changed

- Installation documentation now prioritizes PyPI and pipx usage after the
  first PyPI release.

## [4.1.0] - 2026-08-09

### Added

- Reproducible historical backtesting with explicit UTC ranges, saved normalized
  candle CSV input, declared execution assumptions, performance metrics, and
  buy-and-hold plus SMA direction baselines.
- Historical Bybit V5 candle pagination for date-range evaluation.

## [4.0.0] - 2026-08-09

### Added

- Installable `bybit_predict` package and CLI.
- Bybit V5 public market-data client with typed candles.
- Stateless legacy rule-based signal strategy.
- Discord slash-command interface and environment-based configuration.
- Automated tests, linting, type checks, CI, and dependency updates.

### Changed

- Public market analysis no longer requires Bybit API credentials.
- Discord configuration now uses environment variables instead of a tracked JSON file.
- `LegacyRuleBasedStrategy` intentionally uses the complete analysis window,
  UTC time handling, and correctly aligned bearish Fibonacci labels. See
  [legacy strategy migration notes](docs/legacy-strategy-changes.md).

## [3.1] - Legacy release

- Latest release before the v4 architecture modernization.

[Unreleased]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.8...HEAD
[4.1.8]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.7...v4.1.8
[4.1.7]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.6...v4.1.7
[4.1.6]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.5...v4.1.6
[4.1.5]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.4...v4.1.5
[4.1.4]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.3...v4.1.4
[4.1.3]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.2...v4.1.3
[4.1.2]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.1...v4.1.2
[4.1.1]: https://github.com/KageRyo/Bybit-Predict/compare/v4.1.0...v4.1.1
[4.1.0]: https://github.com/KageRyo/Bybit-Predict/compare/v4.0.0...v4.1.0
[4.0.0]: https://github.com/KageRyo/Bybit-Predict/compare/v3.1...v4.0.0
[3.1]: https://github.com/KageRyo/Bybit-Predict/releases/tag/v3.1
[#47]: https://github.com/KageRyo/Bybit-Predict/issues/47
[#48]: https://github.com/KageRyo/Bybit-Predict/issues/48
[#49]: https://github.com/KageRyo/Bybit-Predict/issues/49
[#50]: https://github.com/KageRyo/Bybit-Predict/issues/50
[#51]: https://github.com/KageRyo/Bybit-Predict/issues/51
[#52]: https://github.com/KageRyo/Bybit-Predict/issues/52
[#53]: https://github.com/KageRyo/Bybit-Predict/issues/53
[#54]: https://github.com/KageRyo/Bybit-Predict/issues/54
[#64]: https://github.com/KageRyo/Bybit-Predict/issues/64
[#65]: https://github.com/KageRyo/Bybit-Predict/issues/65
[#66]: https://github.com/KageRyo/Bybit-Predict/issues/66
[#73]: https://github.com/KageRyo/Bybit-Predict/issues/73
[#81]: https://github.com/KageRyo/Bybit-Predict/pull/81
