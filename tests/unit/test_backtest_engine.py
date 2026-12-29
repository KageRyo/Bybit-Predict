from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta

import pytest

from bybit_predict.backtest.engine import BacktestEngine
from bybit_predict.backtest.metrics import annualized_sharpe, maximum_drawdown, periods_per_year
from bybit_predict.exceptions import BacktestError
from bybit_predict.models import Candle, PredictionResult, SignalTrend
from bybit_predict.presentation import format_backtest_result_text


def candle(index: int, *, open_price: float, close: float) -> Candle:
    return Candle(
        timestamp=datetime(2024, 1, 1, tzinfo=UTC) + timedelta(hours=4 * index),
        open=open_price,
        high=max(open_price, close) + 1,
        low=min(open_price, close) - 1,
        close=close,
        volume=100 + index,
    )


def candle_at(timestamp: datetime, index: int) -> Candle:
    return Candle(
        timestamp=timestamp,
        open=10 + index,
        high=12 + index,
        low=9 + index,
        close=11 + index,
        volume=100 + index,
    )


def result_for(candles: tuple[Candle, ...], trend: SignalTrend) -> PredictionResult:
    return PredictionResult(
        symbol="BTCUSDT",
        interval="240",
        strategy="test-strategy",
        trend=trend,
        signal_strength=1.0 if trend is not SignalTrend.NEUTRAL else 0.0,
        candle_count=len(candles),
        period_start=candles[0].timestamp,
        period_end=candles[-1].timestamp,
        bullish_power=1.0,
        bearish_power=0.0,
        reference_levels=(),
        time_references=(),
    )


@dataclass
class FixedStrategy:
    trend: SignalTrend
    name: str = "fixed"
    minimum_candles: int = 2
    windows: list[tuple[Candle, ...]] = field(default_factory=list)

    def analyze(
        self, candles: tuple[Candle, ...], *, symbol: str, interval: str
    ) -> PredictionResult:
        self.windows.append(candles)
        return result_for(candles, self.trend)


def test_engine_uses_closed_trailing_window_then_next_candle_execution() -> None:
    candles = (
        candle(0, open_price=10, close=10),
        candle(1, open_price=10, close=11),
        candle(2, open_price=12, close=13),
        candle(3, open_price=13, close=12),
    )
    strategy = FixedStrategy(SignalTrend.BULLISH)

    result = BacktestEngine(strategy, analysis_window=2).run(
        candles, symbol="BTCUSDT", interval="240"
    )

    assert [tuple(item.timestamp for item in window) for window in strategy.windows] == [
        (candles[0].timestamp, candles[1].timestamp),
        (candles[1].timestamp, candles[2].timestamp),
    ]
    assert result.signal_count == 2
    assert result.trade_count == 2
    assert result.trades[0].signal_timestamp == candles[1].timestamp
    assert result.trades[0].entry_timestamp == candles[2].timestamp
    assert result.trades[0].entry_price == 12
    assert result.trades[0].exit_price == 13
    assert result.metrics.directional_accuracy == pytest.approx(0.5)
    assert result.metrics.win_rate == pytest.approx(0.5)
    assert result.metrics.total_return == pytest.approx(0.0)
    assert result.baselines[0].name == "buy-and-hold"
    assert result.baselines[0].total_return == pytest.approx(0.0)


def test_engine_keeps_neutral_signals_in_cash_and_marks_inapplicable_metrics() -> None:
    candles = tuple(candle(index, open_price=10 + index, close=10 + index) for index in range(4))

    result = BacktestEngine(FixedStrategy(SignalTrend.NEUTRAL), analysis_window=2).run(
        candles, symbol="BTCUSDT", interval="240"
    )

    assert result.trade_count == 0
    assert result.metrics.directional_accuracy is None
    assert result.metrics.win_rate is None
    assert result.metrics.average_trade_return is None
    assert result.metrics.total_return == 0
    assert result.metrics.maximum_drawdown == 0
    assert result.metrics.sharpe_ratio is None
    assert len(result.equity_curve) == result.signal_count
    assert all(point.value == 1.0 for point in result.equity_curve)


def test_engine_applies_fee_and_slippage_to_trade_returns() -> None:
    candles = (
        candle(0, open_price=10, close=10),
        candle(1, open_price=10, close=11),
        candle(2, open_price=12, close=13),
    )

    result = BacktestEngine(
        FixedStrategy(SignalTrend.BULLISH), analysis_window=2, fee_rate=0.01, slippage_rate=0.01
    ).run(candles, symbol="BTCUSDT", interval="240")

    trade = result.trades[0]
    assert trade.entry_price == pytest.approx(12.12)
    assert trade.exit_price == pytest.approx(12.87)
    assert trade.net_return == pytest.approx(trade.gross_return - 0.02)
    assert result.assumptions.fee_rate == 0.01
    assert result.assumptions.slippage_rate == 0.01
    assert result.baselines[0].total_return == pytest.approx(12.87 / 12.12 - 1 - 0.02)


def test_equity_stays_at_zero_after_a_short_loses_more_than_everything() -> None:
    falling = tuple(candle(i, open_price=30 - i, close=30 - i) for i in range(12))
    tripling = tuple(candle(i, open_price=10, close=30) for i in (12, 13))

    result = BacktestEngine(FixedStrategy(SignalTrend.BEARISH), analysis_window=12).run(
        falling + tripling, symbol="BTCUSDT", interval="240"
    )

    assert [trade.net_return for trade in result.trades] == [-2.0, -2.0]
    assert [point.value for point in result.equity_curve] == [0.0, 0.0]
    assert result.metrics.total_return == -1.0
    assert result.metrics.maximum_drawdown == -1.0
    sma = next(item for item in result.baselines if item.name == "sma-10-20-direction")
    assert (sma.trade_count, sma.total_return) == (2, -1.0)


def test_directional_accuracy_is_explicitly_close_to_close_at_gap_open() -> None:
    candles = (
        candle(0, open_price=100, close=100),
        candle(1, open_price=100, close=100),
        candle(2, open_price=120, close=101),
    )

    result = BacktestEngine(FixedStrategy(SignalTrend.BULLISH), analysis_window=2).run(
        candles, symbol="BTCUSDT", interval="240"
    )
    report = format_backtest_result_text(result)

    assert result.metrics.directional_accuracy == 1.0
    assert result.metrics.win_rate == 0.0
    assert result.trades[0].net_return < 0
    assert "  Close-to-close directional accuracy: 100.00%" in report
    assert "  Directional accuracy:" not in report


def test_sma_baseline_does_not_build_full_close_prefix_each_step() -> None:
    class SliceTrackingCandles:
        def __init__(self, values: tuple[Candle, ...]) -> None:
            self.values = values
            self.large_slices: list[slice] = []

        def __len__(self) -> int:
            return len(self.values)

        def __iter__(self):
            return iter(self.values)

        def __getitem__(self, index: int | slice) -> Candle | tuple[Candle, ...]:
            if isinstance(index, slice) and (index.stop or len(self.values)) > 20:
                self.large_slices.append(index)
            return self.values[index]

    candles = SliceTrackingCandles(
        tuple(candle(index, open_price=100 + index, close=100 + index) for index in range(25))
    )
    engine = BacktestEngine(FixedStrategy(SignalTrend.NEUTRAL), analysis_window=2)

    engine._sma_direction_return(candles)  # type: ignore[arg-type]

    assert candles.large_slices == []


def test_sma_baseline_matches_the_existing_execution_results() -> None:
    closes = (
        100,
        101,
        103,
        102,
        105,
        104,
        106,
        108,
        107,
        110,
        109,
        111,
        114,
        112,
        115,
        113,
        116,
        118,
        117,
        120,
        119,
        121,
        118,
        122,
        124,
        123,
        126,
        125,
        127,
        130,
    )
    candles = tuple(
        candle(index, open_price=100 + index / 10, close=close)
        for index, close in enumerate(closes)
    )
    engine = BacktestEngine(
        FixedStrategy(SignalTrend.NEUTRAL),
        analysis_window=2,
        fee_rate=0.001,
        slippage_rate=0.002,
    )

    sma_return, trade_count = engine._sma_direction_return(candles)

    assert sma_return == pytest.approx(16.922194294728413)
    assert trade_count == 19


def test_engine_requires_one_execution_candle_after_its_window() -> None:
    candles = (candle(0, open_price=10, close=10), candle(1, open_price=10, close=11))

    with pytest.raises(BacktestError, match="more candles"):
        BacktestEngine(FixedStrategy(SignalTrend.BULLISH), analysis_window=2).run(
            candles, symbol="BTCUSDT", interval="240"
        )


def test_engine_rejects_a_candle_gap_before_strategy_analysis() -> None:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    candles = tuple(candle_at(start + timedelta(hours=4 * index), index) for index in (0, 1, 3))
    strategy = FixedStrategy(SignalTrend.BULLISH)

    with pytest.raises(BacktestError) as error:
        BacktestEngine(strategy, analysis_window=2).run(candles, symbol="BTCUSDT", interval="240")

    message = str(error.value)
    assert "actual=2024-01-01T12:00:00+00:00" in message
    assert "expected=2024-01-01T08:00:00+00:00" in message
    assert "interval=240" in message
    assert strategy.windows == []


def test_engine_reports_the_first_gap_when_multiple_candles_are_missing() -> None:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    candles = tuple(candle_at(start + timedelta(hours=4 * index), index) for index in (0, 1, 3, 5))

    with pytest.raises(BacktestError) as error:
        BacktestEngine(FixedStrategy(SignalTrend.BULLISH), analysis_window=2).run(
            candles, symbol="BTCUSDT", interval="240"
        )

    message = str(error.value)
    assert "actual=2024-01-01T12:00:00+00:00" in message
    assert "expected=2024-01-01T08:00:00+00:00" in message
    assert "actual=2024-01-01T20:00:00+00:00" not in message


def test_metric_helpers_cover_drawdown_sharpe_and_interval_scaling() -> None:
    assert maximum_drawdown((1.0, 1.2, 0.9, 1.1)) == pytest.approx(-0.25)
    assert annualized_sharpe((0.0, 0.0), 365) is None
    assert annualized_sharpe((0.01, -0.01, 0.02), 365) is not None
    assert periods_per_year("240") == 2190
    assert periods_per_year("D") == 365


@pytest.mark.parametrize(
    ("trend", "close", "cost", "entry", "exit", "gross", "net"),
    [
        (SignalTrend.BULLISH, 90, 0, 100, 90, -0.10, -0.10),
        (SignalTrend.BULLISH, 110, 0, 100, 110, 0.10, 0.10),
        (SignalTrend.BEARISH, 90, 0, 100, 90, 0.10, 0.10),
        (SignalTrend.BEARISH, 110, 0, 100, 110, -0.10, -0.10),
        (SignalTrend.BULLISH, 90, 0.01, 101, 89.1, 89.1 / 101 - 1, -0.1378217821782178),
        (SignalTrend.BULLISH, 110, 0.01, 101, 108.9, 108.9 / 101 - 1, 0.0582178217821782),
        (SignalTrend.BEARISH, 90, 0.01, 99, 90.9, 1 - 90.9 / 99, 0.0618181818181818),
        (SignalTrend.BEARISH, 110, 0.01, 99, 111.1, 1 - 111.1 / 99, -0.1422222222222222),
    ],
)
def test_linear_trade_returns_use_entry_notional(
    trend: SignalTrend,
    close: float,
    cost: float,
    entry: float,
    exit: float,
    gross: float,
    net: float,
) -> None:
    candles = (
        candle(0, open_price=100, close=100),
        candle(1, open_price=100, close=100),
        candle(2, open_price=100, close=close),
    )
    result = BacktestEngine(
        FixedStrategy(trend), analysis_window=2, fee_rate=cost, slippage_rate=cost
    ).run(candles, symbol="BTCUSDT", interval="240")

    trade = result.trades[0]
    assert trade.entry_price == pytest.approx(entry)
    assert trade.exit_price == pytest.approx(exit)
    assert trade.gross_return == pytest.approx(gross)
    assert trade.net_return == pytest.approx(net)
    assert result.metrics.total_return == pytest.approx(net)


@pytest.mark.parametrize(("cost", "expected"), [(0, 0.10), (0.01, 0.0618181818181818)])
def test_bearish_sma_baseline_uses_linear_trade_return(cost: float, expected: float) -> None:
    warmup = tuple(candle(index, open_price=120 - index, close=120 - index) for index in range(20))
    candles = (*warmup, candle(20, open_price=100, close=90))
    result = BacktestEngine(
        FixedStrategy(SignalTrend.BEARISH),
        analysis_window=20,
        fee_rate=cost,
        slippage_rate=cost,
    ).run(candles, symbol="BTCUSDT", interval="240")

    sma = next(baseline for baseline in result.baselines if baseline.name == "sma-10-20-direction")
    assert result.metrics.total_return == pytest.approx(expected)
    assert sma.total_return == pytest.approx(expected)
    assert result.trade_count == sma.trade_count == 1


def test_backtest_report_declares_linear_return_model() -> None:
    candles = tuple(candle(index, open_price=100, close=100) for index in range(3))
    result = BacktestEngine(FixedStrategy(SignalTrend.BULLISH), analysis_window=2).run(
        candles, symbol="BTCUSDT", interval="240"
    )

    assert "  Return model: linear contract, entry-notional denominator" in (
        format_backtest_result_text(result)
    )


@pytest.mark.parametrize(
    ("closes", "expected"),
    [
        ((80, 106.25, 100 * 0.9 / 0.85), -0.20),
        ((80, 90), -0.28),
        ((120, 75), -0.25),
    ],
)
def test_engine_drawdown_includes_initial_equity(
    closes: tuple[float, ...], expected: float
) -> None:
    candles = tuple(
        candle(index, open_price=100, close=close)
        for index, close in enumerate((100, 100, *closes))
    )
    result = BacktestEngine(FixedStrategy(SignalTrend.BULLISH), analysis_window=2).run(
        candles, symbol="BTCUSDT", interval="240"
    )

    assert result.metrics.maximum_drawdown == pytest.approx(expected)


def test_drawdown_fix_preserves_execution_metrics_and_public_result() -> None:
    candles = tuple(
        candle(index, open_price=100, close=close)
        for index, close in enumerate((100, 100, 80, 106.25, 100 * 0.9 / 0.85))
    )
    result = BacktestEngine(FixedStrategy(SignalTrend.BULLISH), analysis_window=2).run(
        candles, symbol="BTCUSDT", interval="240"
    )

    assert result.metrics.maximum_drawdown == pytest.approx(-0.20)
    assert result.trade_count == result.signal_count == 3
    assert result.metrics.total_return == pytest.approx(-0.10)
    assert result.metrics.win_rate == pytest.approx(2 / 3)
    assert result.metrics.directional_accuracy == pytest.approx(1 / 3)
    assert result.metrics.average_trade_return == pytest.approx(-0.0262254901960784)
    assert result.metrics.sharpe_ratio == pytest.approx(-8.154485640067675)
    assert [point.value for point in result.equity_curve] == pytest.approx([0.8, 0.85, 0.9])
    assert [point.timestamp for point in result.equity_curve] == [
        execution.timestamp for execution in candles[2:]
    ]
    assert set(asdict(result)) == {
        "symbol",
        "interval",
        "strategy",
        "period_start",
        "period_end",
        "candle_count",
        "signal_count",
        "trade_count",
        "assumptions",
        "metrics",
        "baselines",
        "trades",
        "equity_curve",
    }
