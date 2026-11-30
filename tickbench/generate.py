"""Deterministic synthetic tick data: trades and quotes written as Parquet.

Timestamps are strictly increasing integers (microseconds), so every as-of join
and "first/last" aggregate has exactly one correct answer.
"""
import argparse
from pathlib import Path

import numpy as np
import polars as pl

SCALES = {"tiny": 10_000, "small": 1_000_000, "medium": 5_000_000}
LAYOUTS = ("sorted", "shuffled")  # row order in the files
QUOTES_PER_TRADE = 4
SYMBOLS = np.array([f"SYM{i:02d}" for i in range(20)])
START_US = 1_767_225_600_000_000  # 2026-01-01 00:00 UTC
MEAN_QUOTE_GAP_US = 250
TICK_SIZE = 0.01
BASE_TICKS = 10_000


def _ticks(rng: np.random.Generator, rows: int, mean_gap_us: int) -> pl.DataFrame:
    """Timestamps, skewed symbols and a per-symbol random-walk mid price in ticks."""
    weights = 1.0 / np.arange(1, len(SYMBOLS) + 1)
    frame = pl.DataFrame(
        {
            "ts": START_US + np.cumsum(rng.integers(1, 2 * mean_gap_us, rows)),
            "symbol": SYMBOLS[rng.choice(len(SYMBOLS), rows, p=weights / weights.sum())],
            "step": rng.integers(-1, 2, rows),
        }
    )
    mid = (pl.col("step").cum_sum().over("symbol") + BASE_TICKS).alias("mid")
    return frame.with_columns(mid).drop("step")


def make_trades(rng: np.random.Generator, rows: int) -> pl.DataFrame:
    ticks = _ticks(rng, rows, MEAN_QUOTE_GAP_US * QUOTES_PER_TRADE)
    sizes = pl.Series("size", rng.integers(1, 1_000, rows))
    return ticks.with_columns(sizes).select(
        "ts", "symbol", (pl.col("mid") * TICK_SIZE).alias("price"), "size"
    )


def make_quotes(rng: np.random.Generator, rows: int) -> pl.DataFrame:
    ticks = _ticks(rng, rows, MEAN_QUOTE_GAP_US)
    half_spread = pl.Series("half_spread", rng.integers(1, 5, rows))
    return ticks.with_columns(half_spread).select(
        "ts",
        "symbol",
        ((pl.col("mid") - pl.col("half_spread")) * TICK_SIZE).alias("bid"),
        ((pl.col("mid") + pl.col("half_spread")) * TICK_SIZE).alias("ask"),
    )


def dataset_name(scale: str, layout: str) -> str:
    return scale if layout == "sorted" else f"{scale}-{layout}"


def write_dataset(data_dir: Path, trades: int, seed: int = 42, layout: str = "sorted") -> None:
    if trades <= 0:
        raise ValueError(f"trades must be positive, got {trades}")
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; choose from {LAYOUTS}")
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    tables = {
        "trades": make_trades(rng, trades),
        "quotes": make_quotes(rng, trades * QUOTES_PER_TRADE),
    }
    for name, table in tables.items():
        if layout == "shuffled":
            table = table.sample(fraction=1.0, shuffle=True, seed=seed)
        table.write_parquet(data_dir / f"{name}.parquet")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", choices=SCALES, default="small")
    parser.add_argument("--layout", choices=LAYOUTS, default="sorted")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    data_dir = Path("data") / dataset_name(args.scale, args.layout)
    write_dataset(data_dir, SCALES[args.scale], args.seed, args.layout)
    print(f"Wrote {SCALES[args.scale]:,} trades to {data_dir}")


if __name__ == "__main__":
    main()
