import pytest

from quantitative_data_pipeline.reporting.runs import (
    find_latest_run,
    list_runs,
    load_run,
)


def test_list_runs_is_newest_first_and_skips_dirs_without_run_json(make_run, tmp_path):
    make_run("20261120_090000_aaaaaaaa")
    make_run("20261121_100000_bbbbbbbb")
    make_run(
        "20261122_110000_cccccccc", write_run_json=False
    )  # still running / crashed

    names = [p.name for p in list_runs(tmp_path / "logs")]

    assert names == ["20261121_100000_bbbbbbbb", "20261120_090000_aaaaaaaa"]


def test_find_latest_run_returns_the_newest_completed_run(make_run, tmp_path):
    make_run("20261120_090000_aaaaaaaa")
    newest = make_run("20261121_100000_bbbbbbbb")

    assert find_latest_run(tmp_path / "logs") == newest


def test_find_latest_run_raises_when_there_are_no_runs(tmp_path):
    with pytest.raises(FileNotFoundError):
        find_latest_run(tmp_path / "does-not-exist")


def test_load_run_reads_tables_with_plain_string_sides(make_run):
    art = load_run(make_run())

    assert len(art.equity) == 5
    assert list(art.fills["side"]) == ["BUY", "SELL"]
    assert art.fills["side"].map(type).eq(str).all()
    assert art.run_id == "20261121_100000_aaaaaaaa"


def test_load_run_handles_a_run_with_no_fills(make_run):
    art = load_run(make_run(fills=0))

    assert art.fills.empty
    assert "fee" in art.fills.columns  # schema is written even with no rows


def test_load_run_requires_run_json(make_run):
    with pytest.raises(FileNotFoundError):
        load_run(make_run(write_run_json=False))
