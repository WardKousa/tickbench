"""Verify the engines agree, then benchmark every engine on every workload."""
import argparse
import csv
import json
import os
import platform
import random
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import psutil

from tickbench.engines import LAYOUT_ENGINES, WORKLOADS
from tickbench.generate import LAYOUTS, SCALES, dataset_name

CSV_FIELDS = ("engine", "workload", "rep", "seconds", "rows", "peak_memory_mb")
PACKAGES = ("duckdb", "polars")
GB = 1024 ** 3


def run_module(module: str, arguments: list[str], threads: int) -> str:
    environment = {**os.environ, "POLARS_MAX_THREADS": str(threads)}
    completed = subprocess.run(
        [sys.executable, "-m", module, *arguments],
        capture_output=True, text=True, env=environment,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"{module} {' '.join(arguments)} failed:\n{completed.stderr}")
    return completed.stdout


def benchmark(data_dir: Path, engines: tuple[str, ...], threads: int, reps: int,
              warmup: int, seed: int) -> list[dict]:
    order = random.Random(seed)
    rows = []
    for workload in WORKLOADS:
        # Shuffle so no engine always runs first.
        for engine in order.sample(engines, len(engines)):
            output = run_module("tickbench.worker", [
                "--engine", engine, "--workload", workload, "--data", str(data_dir),
                "--threads", str(threads), "--reps", str(reps), "--warmup", str(warmup),
            ], threads)
            result = json.loads(output.strip().splitlines()[-1])
            rows.extend(
                {**{key: result[key] for key in CSV_FIELDS if key in result},
                 "rep": rep, "seconds": seconds}
                for rep, seconds in enumerate(result["times_s"], start=1)
            )
            print(f"done: {workload} / {engine}")
    return rows


def describe_environment(scale: str, layout: str, threads: int, reps: int, warmup: int,
                         seed: int) -> dict:
    return {
        "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "os": platform.platform(),
        "cpu": platform.processor(),
        "logical_cpus": psutil.cpu_count(),
        "ram_total_gb": round(psutil.virtual_memory().total / GB, 1),
        "ram_free_at_start_gb": round(psutil.virtual_memory().available / GB, 1),
        "python": platform.python_version(),
        "versions": {name: version(name) for name in PACKAGES},
        "scale": scale, "layout": layout, "trades": SCALES[scale],
        "threads": threads, "reps": reps, "warmup": warmup, "order_seed": seed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", choices=SCALES, default="small")
    parser.add_argument("--layout", choices=LAYOUTS, default="sorted")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--reps", type=int, default=7)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.reps < 1 or args.threads < 1 or args.warmup < 0:
        parser.error("--reps and --threads must be at least 1, --warmup at least 0")

    name = dataset_name(args.scale, args.layout)
    data_dir = Path("data") / name
    if not (data_dir / "quotes.parquet").exists():
        parser.error(f"no data in {data_dir}; run: python -m tickbench.generate "
                     f"--scale {args.scale} --layout {args.layout}")

    environment = describe_environment(
        args.scale, args.layout, args.threads, args.reps, args.warmup, args.seed)
    print(run_module("tickbench.verify", [
        "--data", str(data_dir), "--threads", str(args.threads), "--layout", args.layout,
    ], args.threads))
    rows = benchmark(data_dir, LAYOUT_ENGINES[args.layout], args.threads, args.reps,
                     args.warmup, args.seed)

    results = Path("results")
    results.mkdir(exist_ok=True)
    with open(results / f"{name}-runs.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    (results / f"{name}-environment.json").write_text(json.dumps(environment, indent=2))
    print(f"Saved results/{name}-runs.csv")


if __name__ == "__main__":
    main()
