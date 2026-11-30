"""Both engines must give correct and identical answers before any timing counts."""
import polars as pl
import pytest

from tickbench.engines import ENGINES, WORKLOADS, load_engine
from tickbench.generate import write_dataset
from tickbench.verify import assert_same_result


def result_of(engine_name, workload, data_dir):
    engine = load_engine(engine_name)
    run = engine.make_runner(data_dir, threads=2)
    return engine.to_frame(run(workload))


@pytest.fixture(scope="module")
def tiny_data(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("tiny")
    write_dataset(data_dir, trades=5_000, seed=7)
    return data_dir


@pytest.fixture
def handmade_data(tmp_path):
    pl.DataFrame(
        {"ts": [10, 20, 30], "symbol": ["A", "A", "B"], "price": [1.0, 3.0, 5.0], "size": [1, 2, 3]}
    ).write_parquet(tmp_path / "trades.parquet")
    pl.DataFrame(
        {"ts": [5, 20, 25], "symbol": ["A", "A", "A"], "bid": [0.9, 2.9, 3.9], "ask": [1.1, 3.1, 4.1]}
    ).write_parquet(tmp_path / "quotes.parquet")
    return tmp_path


@pytest.mark.parametrize("engine_name", ENGINES)
def test_asof_picks_latest_quote_at_or_before_each_trade(engine_name, handmade_data):
    result = result_of(engine_name, "asof", handmade_data).sort("ts")

    # Trade at 20 matches the quote at 20; symbol B has no quote at all.
    assert result["bid"].to_list() == [0.9, 2.9, None]


@pytest.mark.parametrize("engine_name", ENGINES)
def test_ohlcv_aggregates_one_bar_per_symbol(engine_name, handmade_data):
    result = result_of(engine_name, "ohlcv", handmade_data).sort("symbol")

    assert result["open"].to_list() == [1.0, 5.0]
    assert result["close"].to_list() == [3.0, 5.0]
    assert result["volume"].to_list() == [3, 3]


@pytest.mark.parametrize("engine_name", ENGINES)
def test_rolling_average_restarts_for_each_symbol(engine_name, handmade_data):
    result = result_of(engine_name, "rolling", handmade_data).sort("ts")

    assert result["avg_price"].to_list() == [1.0, 2.0, 5.0]


@pytest.mark.parametrize("workload", WORKLOADS)
def test_engines_agree_on_generated_data(workload, tiny_data):
    first, *others = [result_of(name, workload, tiny_data) for name in ENGINES]

    for other in others:
        assert_same_result(workload, first, other)


def test_generator_is_deterministic(tmp_path):
    write_dataset(tmp_path / "a", trades=1_000, seed=1)
    write_dataset(tmp_path / "b", trades=1_000, seed=1)

    for name in ("trades.parquet", "quotes.parquet"):
        assert pl.read_parquet(tmp_path / "a" / name).equals(pl.read_parquet(tmp_path / "b" / name))
