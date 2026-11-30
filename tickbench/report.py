"""Summarise benchmark runs (all input layouts found) as a table and a chart."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import NamedTuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from tickbench.engines import LAYOUT_ENGINES, WORKLOADS  # noqa: E402
from tickbench.generate import LAYOUTS, SCALES, dataset_name  # noqa: E402

LABELS = {"duckdb": "DuckDB", "polars": "Polars, assumes sorted", "polars_sort": "Polars, sorts first"}
TITLES = {
    "asof": "As-of join (trades to latest quote)",
    "ohlcv": "One-second OHLCV bars",
    "rolling": "Rolling 100-trade average",
}
# Colour shows the input layout; each bar is also labelled in words.
LAYOUT_COLOURS = {"sorted": "#2a78d6", "shuffled": "#eb6834"}
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"


class Summary(NamedTuple):
    median_s: float
    min_s: float
    max_s: float
    peak_memory_mb: float


class Case(NamedTuple):
    engine: str
    layout: str


def summarise(csv_path: Path) -> dict[tuple[str, str], Summary]:
    times, memory = defaultdict(list), {}
    with open(csv_path, newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["workload"], row["engine"])
            times[key].append(float(row["seconds"]))
            memory[key] = float(row["peak_memory_mb"])
    return {
        key: Summary(median(values), min(values), max(values), memory[key])
        for key, values in times.items()
    }


def load_results(results_dir: Path, scale: str) -> dict[tuple[str, Case], Summary]:
    combined = {}
    for layout in LAYOUTS:
        path = results_dir / f"{dataset_name(scale, layout)}-runs.csv"
        if path.exists():
            combined.update({
                (workload, Case(engine, layout)): summary
                for (workload, engine), summary in summarise(path).items()
            })
    return combined


def cases_in(results: dict) -> list[Case]:
    ordered = [Case(engine, layout) for layout in LAYOUTS for engine in LAYOUT_ENGINES[layout]]
    present = {case for _, case in results}
    return sorted((c for c in ordered if c in present), key=lambda c: c.engine)


def table(results: dict) -> str:
    lines = [f"{'workload':<9}{'engine':<24}{'input':<10}{'median ms':>10}{'min':>8}"
             f"{'max':>8}{'peak MB':>9}"]
    for workload in WORKLOADS:
        for case in cases_in(results):
            s = results[(workload, case)]
            lines.append(
                f"{workload:<9}{LABELS[case.engine]:<24}{case.layout:<10}"
                f"{s.median_s * 1000:>10.1f}{s.min_s * 1000:>8.1f}{s.max_s * 1000:>8.1f}"
                f"{s.peak_memory_mb:>9.0f}"
            )
    return "\n".join(lines)


def _draw_panel(axis, workload: str, results: dict) -> None:
    cases = cases_in(results)
    rows = [results[(workload, case)] for case in cases]
    medians = [r.median_s * 1000 for r in rows]
    spread = [
        [(r.median_s - r.min_s) * 1000 for r in rows],
        [(r.max_s - r.median_s) * 1000 for r in rows],
    ]
    positions = range(len(cases))
    axis.barh(positions, medians, height=0.65, xerr=spread,
              color=[LAYOUT_COLOURS[c.layout] for c in cases],
              error_kw={"ecolor": MUTED, "capsize": 2, "lw": 1})
    for position, row, value in zip(positions, rows, medians):
        axis.annotate(f"{value:.0f} ms", (row.max_s * 1000, position), xytext=(6, 0),
                      textcoords="offset points", va="center", color=INK, fontsize=8)
    names = [f"{LABELS[c.engine]} · {c.layout} input" for c in cases]
    axis.set_yticks(positions, names, color=INK, fontsize=8)
    axis.invert_yaxis()
    axis.set_title(TITLES[workload], loc="left", color=INK, fontsize=11)
    axis.set_xlim(0, max(r.max_s for r in rows) * 1000 * 1.15)
    axis.tick_params(axis="x", colors=MUTED, labelsize=8)
    axis.tick_params(length=0)
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.set_facecolor(SURFACE)
    for side in ("top", "right", "bottom", "left"):
        axis.spines[side].set_visible(False)


def draw(results: dict, subtitle: str, output: Path) -> None:
    figure, axes = plt.subplots(len(WORKLOADS), 1, figsize=(9, 8), facecolor=SURFACE)
    for axis, workload in zip(axes, WORKLOADS):
        _draw_panel(axis, workload, results)
    figure.suptitle(f"Median query time, lower is better\n{subtitle}", x=0.02, ha="left",
                    color=INK, fontsize=12)
    figure.tight_layout()
    figure.savefig(output, dpi=160, facecolor=SURFACE)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", choices=SCALES, default="small")
    args = parser.parse_args()
    results_dir = Path("results")
    results = load_results(results_dir, args.scale)
    if not results:
        parser.error(f"no results for {args.scale}; run: python -m tickbench.runner")
    print(table(results))
    chart = results_dir / f"{args.scale}-chart.png"
    draw(results, f"{SCALES[args.scale]:,} trades; whiskers show fastest and slowest run", chart)
    print(f"Saved {chart}")


if __name__ == "__main__":
    main()
