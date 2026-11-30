"""Engine registry.

Every engine module provides:
  make_runner(data_dir, threads) -> run(workload) -> handle   (the timed part)
  row_count(handle) -> int
  to_frame(handle) -> polars.DataFrame                        (verification only)

Engines are imported lazily so a benchmark process only loads the one it measures.
"""
import importlib
from types import ModuleType

ENGINES = ("duckdb", "polars", "polars_sort")
WORKLOADS = ("asof", "ohlcv", "rolling")
# Plain "polars" assumes the input is sorted by time, so it would be wrong on shuffled rows.
LAYOUT_ENGINES = {"sorted": ENGINES, "shuffled": ("duckdb", "polars_sort")}
_MODULES = {
    "duckdb": "duckdb_engine",
    "polars": "polars_engine",
    "polars_sort": "polars_sort_engine",
}


def load_engine(name: str) -> ModuleType:
    if name not in _MODULES:
        raise ValueError(f"Unknown engine {name!r}; choose from {ENGINES}")
    return importlib.import_module(f"{__name__}.{_MODULES[name]}")
