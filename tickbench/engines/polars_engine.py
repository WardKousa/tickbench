"""Polars implementation of the workloads.

Thread count is fixed by the POLARS_MAX_THREADS environment variable, which must
be set before Polars is imported (the benchmark runner does this).
"""
from collections.abc import Callable
from pathlib import Path

import polars as pl

BAR_US = 1_000_000
ROLLING_ROWS = 100


def _asof(trades: pl.LazyFrame, quotes: pl.LazyFrame) -> pl.LazyFrame:
    # The data is globally sorted by ts, so the per-symbol sortedness check is skipped.
    joined = trades.join_asof(
        quotes, on="ts", by="symbol", strategy="backward", check_sortedness=False
    )
    return joined.select("ts", "symbol", "price", "size", "bid", "ask")


def _ohlcv(trades: pl.LazyFrame, _quotes: pl.LazyFrame) -> pl.LazyFrame:
    # Rows keep their file order inside each group, so first/last mean open/close.
    return trades.group_by("symbol", (pl.col("ts") // BAR_US).alias("bar")).agg(
        open=pl.col("price").first(),
        high=pl.col("price").max(),
        low=pl.col("price").min(),
        close=pl.col("price").last(),
        volume=pl.col("size").sum(),
    )


def _rolling(trades: pl.LazyFrame, _quotes: pl.LazyFrame) -> pl.LazyFrame:
    average = pl.col("price").rolling_mean(window_size=ROLLING_ROWS, min_samples=1)
    return trades.select("ts", "symbol", average.over("symbol").alias("avg_price"))


QUERIES = {"asof": _asof, "ohlcv": _ohlcv, "rolling": _rolling}


def _as_stored(frame: pl.LazyFrame) -> pl.LazyFrame:
    return frame


def make_runner(
    data_dir: Path,
    threads: int,
    prepare: Callable[[pl.LazyFrame], pl.LazyFrame] = _as_stored,
):
    data_dir = Path(data_dir)

    def run(workload: str) -> pl.DataFrame:
        trades = prepare(pl.scan_parquet(data_dir / "trades.parquet"))
        quotes = prepare(pl.scan_parquet(data_dir / "quotes.parquet"))
        return QUERIES[workload](trades, quotes).collect()

    return run


def row_count(frame: pl.DataFrame) -> int:
    return frame.height


def to_frame(frame: pl.DataFrame) -> pl.DataFrame:
    return frame
