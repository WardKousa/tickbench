"""Time one engine on one workload in a fresh process and print JSON."""
import argparse
import json
import time
from pathlib import Path

import psutil

from tickbench.engines import ENGINES, WORKLOADS, load_engine

BYTES_PER_MB = 1024 * 1024


def peak_memory_mb() -> float:
    info = psutil.Process().memory_info()
    # peak_wset exists on Windows; elsewhere fall back to current resident size.
    return getattr(info, "peak_wset", info.rss) / BYTES_PER_MB


def measure(engine_name: str, workload: str, data_dir: Path, threads: int,
            reps: int, warmup: int) -> dict:
    engine = load_engine(engine_name)
    run = engine.make_runner(data_dir, threads)
    for _ in range(warmup):
        run(workload)
    times = []
    for _ in range(reps):
        start = time.perf_counter()
        handle = run(workload)
        times.append(time.perf_counter() - start)
    return {
        "engine": engine_name,
        "workload": workload,
        "times_s": times,
        "rows": engine.row_count(handle),
        "peak_memory_mb": peak_memory_mb(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=ENGINES, required=True)
    parser.add_argument("--workload", choices=WORKLOADS, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--reps", type=int, required=True)
    parser.add_argument("--warmup", type=int, required=True)
    args = parser.parse_args()
    result = measure(args.engine, args.workload, args.data, args.threads, args.reps, args.warmup)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
