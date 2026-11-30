"""Polars without assuming anything about row order: sort by time, then query."""
from pathlib import Path

import polars as pl

from tickbench.engines import polars_engine

row_count = polars_engine.row_count
to_frame = polars_engine.to_frame


def _sort_by_time(frame: pl.LazyFrame) -> pl.LazyFrame:
    return frame.sort("ts")


def make_runner(data_dir: Path, threads: int):
    return polars_engine.make_runner(data_dir, threads, prepare=_sort_by_time)
