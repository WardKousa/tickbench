"""Check that all engines return the same result for each workload."""
import argparse
from pathlib import Path

import polars as pl
from polars.testing import assert_frame_equal

from tickbench.engines import LAYOUT_ENGINES, WORKLOADS, load_engine

SORT_KEYS = {"asof": ["ts"], "ohlcv": ["symbol", "bar"], "rolling": ["ts"]}
TOLERANCE = 1e-9  # floating-point sums can differ in the last digits


def assert_same_result(workload: str, left: pl.DataFrame, right: pl.DataFrame) -> None:
    keys = SORT_KEYS[workload]
    assert_frame_equal(
        left.sort(keys),
        right.sort(keys),
        check_dtypes=False,
        check_exact=False,
        rel_tol=TOLERANCE,
        abs_tol=TOLERANCE,
    )


def verify(data_dir: Path, workload: str, threads: int, engines: tuple[str, ...]) -> None:
    frames = []
    for name in engines:
        engine = load_engine(name)
        frames.append(engine.to_frame(engine.make_runner(data_dir, threads)(workload)))
    for other in frames[1:]:
        assert_same_result(workload, frames[0], other)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--layout", choices=LAYOUT_ENGINES, default="sorted")
    args = parser.parse_args()
    for workload in WORKLOADS:
        verify(args.data, workload, args.threads, LAYOUT_ENGINES[args.layout])
        print(f"{workload}: engines agree")


if __name__ == "__main__":
    main()
