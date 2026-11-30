"""DuckDB implementation of the workloads."""
from pathlib import Path

import duckdb

QUERIES = {
    # Prevailing quote for every trade.
    "asof": """
        SELECT t.ts, t.symbol, t.price, t.size, q.bid, q.ask
        FROM trades t
        ASOF LEFT JOIN quotes q ON t.symbol = q.symbol AND t.ts >= q.ts
    """,
    # One-second open/high/low/close/volume bars.
    "ohlcv": """
        SELECT symbol, ts // 1000000 AS bar,
               arg_min(price, ts) AS open, max(price) AS high,
               min(price) AS low, arg_max(price, ts) AS close,
               CAST(sum(size) AS BIGINT) AS volume
        FROM trades
        GROUP BY symbol, bar
    """,
    # Average price over the last 100 trades of the same symbol.
    "rolling": """
        SELECT ts, symbol,
               avg(price) OVER (
                   PARTITION BY symbol ORDER BY ts
                   ROWS BETWEEN 99 PRECEDING AND CURRENT ROW
               ) AS avg_price
        FROM trades
    """,
}


def make_runner(data_dir: Path, threads: int):
    connection = duckdb.connect()
    connection.execute(f"SET threads = {int(threads)}")
    for table in ("trades", "quotes"):
        path = (Path(data_dir) / f"{table}.parquet").as_posix().replace("'", "''")
        connection.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{path}')")

    def run(workload: str):
        # Materialise the full result, as Polars' collect() does.
        connection.execute(f"CREATE OR REPLACE TEMP TABLE result AS {QUERIES[workload]}")
        return connection

    return run


def row_count(connection) -> int:
    return connection.execute("SELECT count(*) FROM result").fetchone()[0]


def to_frame(connection):
    return connection.sql("SELECT * FROM result").pl()
