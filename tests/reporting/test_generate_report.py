import json

import pytest

from quantitative_data_pipeline.reporting import generate_report
from quantitative_data_pipeline.reporting.__main__ import main as cli_main


def test_writes_metrics_json_and_self_contained_html(make_run, bars_file):
    run_dir = make_run(data_file=bars_file)

    report = generate_report(run_dir)

    assert report == run_dir / "report" / "report.html"
    metrics = json.loads((run_dir / "report" / "metrics.json").read_text())
    assert metrics["total_return"] == pytest.approx(0.05)
    html = report.read_text()
    assert run_dir.name in html
    assert "Buy &amp; hold" in html
    assert "plotly" in html.lower()
    assert "<script src=" not in html  # plotly.js embedded, no network needed


def test_no_market_data_still_produces_a_report(make_run):
    report = generate_report(make_run())

    html = report.read_text()
    assert "unavailable" in html
    assert "n/a" in html


def test_defaults_to_the_latest_run(make_run, tmp_path):
    make_run("20261120_090000_aaaaaaaa")
    newest = make_run("20261121_100000_bbbbbbbb")

    generate_report(logs_root=tmp_path / "logs")

    assert (newest / "report" / "report.html").is_file()
    assert not (tmp_path / "logs" / "20261120_090000_aaaaaaaa" / "report").exists()


def test_failed_run_and_empty_tables_are_reported(make_run):
    report = generate_report(make_run(exit_code=1, fills=0))

    html = report.read_text()
    assert "FAILED (exit code 1)" in html
    assert "No fills." in html


def test_override_market_data_is_used(make_run, bars_file):
    report = generate_report(make_run(), market_data=bars_file)

    assert str(bars_file) in report.read_text()


def test_cli_report_prints_the_path(make_run, tmp_path, capsys):
    run_dir = make_run()

    assert cli_main(["report", "--run-dir", str(run_dir)]) == 0

    assert capsys.readouterr().out.strip() == str(run_dir / "report" / "report.html")
