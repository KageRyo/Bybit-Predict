# Backtesting and evaluation

`bybit-predict backtest` measures a deterministic strategy against historical
OHLCV candles.

## Reproducible inputs

Every run uses an explicit UTC half-open date range: `--start` is included and
`--end` is excluded. A date such as `2024-01-01` means `2024-01-01T00:00:00Z`.
Offset-aware ISO-8601 timestamps are converted to UTC; naive timestamps are
rejected.

Download a range from Bybit V5 and save its normalized input once:

```bash
bybit-predict backtest BTCUSDT \
  --interval 240 \
  --start 2024-01-01 \
  --end 2025-01-01 \
  --strategy legacy \
  --window 180 \
  --save-data data/btcusdt-2024-4h.csv
```

Run the exact same saved dataset later without a network request:

```bash
bybit-predict backtest BTCUSDT \
  --interval 240 \
  --start 2024-01-01 \
  --end 2025-01-01 \
  --strategy legacy \
  --window 180 \
  --data data/btcusdt-2024-4h.csv
```

The CSV is headered and normalized as `timestamp,open,high,low,close,volume`.
Saving it also writes the required sidecar `<csv-name>.manifest.json`, for
example `btcusdt-2024-4h.csv.manifest.json`. The sidecar is stable sorted-key JSON
with exactly these fields: `schema_version`, `symbol`, `category`, `interval`,
`source`, `requested_start`, `requested_end`, `generated_at`, and
`content_sha256`. It uses schema `1`, source `Bybit V5`, canonical UTC ISO-8601
timestamps, and a SHA-256 hash of the exact UTF-8 bytes written to the CSV.

When `--data` is used, the manifest is mandatory. Before filtering candles or
running the engine, the CLI validates the JSON, schema, source, metadata, the
normalized symbol/category/interval, the requested half-open UTC range, and
the CSV content hash. Missing, malformed, unsupported, mismatched, or tampered
datasets fail with `BacktestError`. Keep
the CSV and its sidecar together, along with the replay command, package
version, and any non-default fee or slippage settings needed to reproduce a
report.

For the CLI, dataset paths must resolve under the current working directory,
which is the trusted root for that invocation. The documented relative
`data/<file>` workflow remains supported; `..` traversal, paths outside the
root, and symlink components are rejected before dataset I/O or backtest
execution. The CSV and derived manifest are opened relative to an anchored
trusted-root directory descriptor without following symlinks. Platforms
without the required descriptor-relative no-follow support fail closed with
`BacktestError`. This boundary applies at the CLI entry point; direct library
calls can still use caller-managed paths such as test or temporary directories.
The CLI requires both dataset files to be regular files; existing hard-linked
outputs and special files such as FIFOs are rejected without blocking.

Bybit's [V5 K-line endpoint](https://bybit-exchange.github.io/docs/v5/market/kline)
supplies K-lines in reverse start-time order and limits each request to 1,000
candles; the client requests pages, normalizes them to UTC, removes overlaps,
and supplies chronological data to the engine. The public API may return a
still-open latest candle, so choose an `--end` safely in the past when
evaluating a completed period.

## Candle continuity

Before a strategy is executed, the engine verifies that every adjacent candle
matches the requested interval. Numeric Bybit intervals use a fixed number of
minutes (`1`, `3`, `5`, `15`, `30`, `60`, `120`, `240`, `360`, or `720`); `D`
uses one day and `W` uses seven days. The interval is case-insensitive for
`D`, `W`, and `M`, and unsupported or ambiguous values fail with
`BacktestError`.

`M` is calendar-based rather than a fixed number of days: every candle must be
at day 1 at `00:00:00` UTC, and the next candle must be the first day of the
next UTC calendar month. All candle timestamps must be timezone-aware UTC
timestamps. If any adjacent pair does not match the expected timestamp, the
backtest fails before strategy analysis and reports the first actual timestamp,
expected timestamp, and normalized interval.

## Execution model

Live CLI analysis and Discord `/predict` use only completed candles. The Bybit adapter checks each candle's close time against one timezone-aware UTC timestamp. It then returns the requested number of closed candles or reports that there is not enough data; it never passes an open candle to the strategy. This filter does not change historical date-range downloads or saved CSV/manifest files.

The engine uses a fixed trailing `--window` of closed candles. For each point
in the evaluation period:

1. The strategy receives only that trailing window and produces a signal at
   its final candle close.
2. A bullish or bearish signal enters at the **next candle open** and exits at
   that **same candle close**. Bearish signals are simulated as short
   positions.
3. A neutral signal holds cash for that candle.

This ordering prevents the strategy from seeing the candle used for simulated
execution. Positions never overlap because each simulated position ends before
the following signal can execute.

The selected date range also supplies the warm-up window: the first possible
execution is the candle immediately after `--window` candles have accumulated.
The report's candle period therefore includes warm-up data before the first
evaluated signal.

`--fee-rate` and `--slippage-rate` are proportional, per-side values and both
default to zero. Slippage worsens each entry and exit according to direction;
fees subtract `2 * fee_rate` from every non-neutral gross return. The report
prints both assumptions. It does not model funding, borrow costs,
liquidation, leverage limits, exchange-specific fee tiers, spread, partial
fills, market impact, order latency, taxes, or unavailable liquidity.

## Metrics

The execution model represents linear contracts with each trade's return measured against its entry execution notional. After adverse-direction slippage adjusts the entry and exit prices, long gross return is `exit_price / entry_price - 1` and short gross return is `1 - exit_price / entry_price`; net return subtracts the declared `2 * fee_rate`. With zero costs, a short from 100 to 90 returns +10%, and a short from 100 to 110 returns −10%. A short can lose more than 100% when the price more than doubles; the trade reports that loss, and equity then stays at zero for the rest of the run. The strategy and SMA directional baseline use this same model. Inverse-contract PnL and spot borrowing are not modeled; support for fetching those market categories does not change the engine's execution assumptions.

All reported returns are decimal ratios rendered as percentages.

| Metric | Definition |
| --- | --- |
| Close-to-close directional accuracy | Share of non-neutral signals whose predicted direction agrees with the next candle close versus the signal candle close. A flat next close is not a correct directional prediction. The public result field remains `directional_accuracy` for compatibility. |
| Win rate | Share of simulated trades with a strictly positive net return after declared fees and slippage. |
| Average trade return | Arithmetic mean of simulated trade net returns. |
| Strategy total return | Compounded return across every evaluation candle; neutral steps contribute zero return. |
| Maximum drawdown | Largest peak-to-trough fall in compounded strategy equity, including starting normalized capital of 1.0 as the initial peak. The reported ratio is negative or zero. |
| Annualized Sharpe ratio | Mean per-candle strategy return divided by sample standard deviation, annualized with crypto's 365-day calendar. It is `N/A` when fewer than two returns exist or variation is zero. The risk-free rate is assumed to be zero. |

Maximum drawdown includes the initial 1.0 reference even when the first trade loses money: post-trade equity values `(0.8, 0.85, 0.9)` produce a maximum drawdown of −20%. The public equity curve continues to contain only post-execution points, one per evaluated candle; this initial reference does not add a timestamp, a trade, or a sample to the Sharpe calculation.

Close-to-close directional accuracy does not compare the signal
direction with the next candle's open-to-close trade return. An adverse gap at
the next open can therefore produce a directionally correct close-to-close
prediction while the simulated trade still loses money; use win rate and the
return metrics to assess execution outcomes.

The engine also reports two baselines over the same execution period:

- **buy-and-hold:** buy at the first executable candle open and hold until the
  final close, using the same declared fee and slippage assumptions;
- **sma-10-20-direction:** go long when the 10-candle simple moving average is
  above the 20-candle average, short when it is below, and use the same
  next-open-to-close execution model.

Baselines give the result something to compare against. Only compare runs that
use the same symbol, timeframe, dataset, window, costs, and execution
assumptions.

## Limitations

Trying many parameter choices on the same data can overfit a strategy, even
when each run is deterministic. Each result describes one historical
simulation under the assumptions above.
