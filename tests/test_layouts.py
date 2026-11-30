"""Shuffling the input rows must not change any engine's answer."""
import polars as pl
import pytest

from tickbench.engines import LAYOUT_ENGINES, WORKLOADS, load_engine
from tickbench.generate import write_dataset
from tickbench.verify import assert_same_result


def result_of(engine_name, workload, data_dir):
    engine = load_engine(engine_name)
    return engine.to_frame(engine.make_runner(data_dir, threads=2)(workload))


@pytest.fixture(scope="module")
def both_layouts(tmp_path_factory):
    root = tmp_path_factory.mktemp("layouts")
    write_dataset(root / "sorted", trades=20_000, seed=3)
    write_dataset(root / "shuffled", trades=20_000, seed=3, layout="shuffled")
    return root


def test_shuffled_layout_holds_the_same_rows_in_another_order(both_layouts):
    for name in ("trades.parquet", "quotes.parquet"):
        ordered = pl.read_parquet(both_layouts / "sorted" / name)
        shuffled = pl.read_parquet(both_layouts / "shuffled" / name)

        assert not shuffled["ts"].is_sorted()
        assert shuffled.sort("ts").equals(ordered)


@pytest.mark.parametrize("workload", WORKLOADS)
@pytest.mark.parametrize("engine_name", LAYOUT_ENGINES["shuffled"])
def test_shuffled_input_gives_the_sorted_answer(engine_name, workload, both_layouts):
    expected = result_of("duckdb", workload, both_layouts / "sorted")

    actual = result_of(engine_name, workload, both_layouts / "shuffled")

    assert_same_result(workload, expected, actual)


def test_unknown_layout_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="layout"):
        write_dataset(tmp_path, trades=100, layout="sideways")
