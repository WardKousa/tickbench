# tickbench

A prototype for a reproducible comparison of columnar engines on tick data.
Current engines: **DuckDB** and **Polars**.

## Run it

```
uv sync
uv run pytest
uv run python -m tickbench.generate --scale small --layout sorted
uv run python -m tickbench.generate --scale small --layout shuffled
uv run python -m tickbench.runner --scale small --layout sorted
uv run python -m tickbench.runner --scale small --layout shuffled
uv run python -m tickbench.report --scale small
```

Scales (trades; quotes are 4x): `tiny` 10k, `small` 1M, `medium` 5M.
`medium` needs several GB of free memory.

## Workloads

| Name      | Question it answers                                          |
|-----------|--------------------------------------------------------------|
| `asof`    | What was the latest quote when each trade happened?          |
| `ohlcv`   | Open, high, low, close and volume per symbol per second      |
| `rolling` | Average price over the last 100 trades of the same symbol    |

## Method

- Synthetic, seeded data, so anyone can regenerate the same rows.
- Two layouts of the same rows: sorted by time, and shuffled.
- Polars is measured two ways: assuming the input is sorted, and sorting it first.
  The first is only valid on sorted input.
- Engines must return matching results before anything is timed.
- Each engine and workload runs in its own process: 1 warm-up run, then 7 timed runs.
- Same thread count for every engine, reading the same Parquet files.
- A timing covers reading the files, running the query and holding the full result.
- Engine order is shuffled with a fixed seed.

## Preliminary results (30 November 2026)

1M trades, 4 threads, DuckDB 2.0.1, Polars 2.2.0, Windows 11 laptop
(Core Ultra 9 185H, 15.4 GB RAM). Median of 7 runs, in milliseconds.

| Engine                 | Input    | asof | ohlcv | rolling |
|------------------------|----------|-----:|------:|--------:|
| DuckDB                 | sorted   |  435 |    24 |     131 |
| DuckDB                 | shuffled |  757 |    46 |     163 |
| Polars, assumes sorted | sorted   |  113 |    20 |      31 |
| Polars, sorts first    | sorted   |  169 |    28 |      43 |
| Polars, sorts first    | shuffled |  240 |    52 |      58 |

![chart](results/small-chart.png)

### What this suggests

- Assuming sorted input explains only part of the as-of join and rolling gap.
  On sorted input, Polars goes from 3.8x to 2.6x faster than DuckDB on `asof`,
  and from 4.2x to 3.0x on `rolling`, once it has to sort first.
- For `ohlcv` the order flips: Polars is ahead only when it may assume sorted
  input. The timing ranges overlap, so this is too close to call.
- On shuffled input Polars remains about 3x faster on `asof` and `rolling`.
- Shuffled input slows both engines.

### Limitations

- Under 2 GB of RAM was free during the runs.
- One data size, one machine, one session.
- Shuffled files compress worse and are larger (44 MB against 28 MB), so the
  shuffled timings mix the effect of row order with the effect of file size.
- Synthetic data: trade and quote prices are independent random walks.
- Peak memory (in `results/`) is per process and includes warm-up runs.

## Open questions

1. What do the query plans and profiles show for `asof` and `rolling`?
2. Does DuckDB benefit if the data is loaded into a sorted table first?
3. How do the engines scale with data size and thread count?

## Next steps

- Add MonetDB and ClickHouse (needs WSL or Docker).
- Add an order book reconstruction workload.
- Run larger scales on a machine with more free memory.
- Repeat on a second machine to check reproducibility.
