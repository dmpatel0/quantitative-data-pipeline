from dash import html

from quantitative_data_pipeline.reporting.app import build_content, create_app
from quantitative_data_pipeline.reporting.summary import build_view


def _walk(component):
    yield component
    children = getattr(component, "children", None)
    if isinstance(children, (list, tuple)):
        for child in children:
            yield from _walk(child)
    elif children is not None:
        yield from _walk(children)


def test_build_content_has_header_kpis_charts_and_fills(make_run, bars_file):
    content = build_content(build_view(make_run(data_file=bars_file)))

    kinds = {type(c).__name__ for item in content for c in _walk(item)}
    assert {"Table", "Graph"} <= kinds


def test_build_content_handles_a_run_with_no_data(make_run):
    content = build_content(build_view(make_run(equity=[], fills=0)))

    assert content  # renders n/a everywhere instead of raising


def test_create_app_lists_runs_newest_first_and_selects_the_latest(make_run, tmp_path):
    make_run("20261120_090000_aaaaaaaa")
    newest = make_run("20261121_100000_bbbbbbbb")

    app = create_app(tmp_path / "logs")

    dropdown = app.layout()["run"]
    assert [o["label"] for o in dropdown.options] == [
        "20261121_100000_bbbbbbbb",
        "20261120_090000_aaaaaaaa",
    ]
    assert dropdown.value == str(newest)


def test_create_app_with_no_runs_and_explicit_run(make_run, tmp_path):
    assert create_app(tmp_path / "nothing").layout()["run"].value is None

    explicit = make_run()
    app = create_app(tmp_path / "elsewhere", initial_run=explicit)
    assert app.layout()["run"].value == str(explicit)


def test_callback_renders_selected_run(make_run, tmp_path):
    run_dir = make_run()
    app = create_app(tmp_path / "logs")
    callback = next(iter(app.callback_map.values()))["callback"]

    out = callback.__wrapped__(str(run_dir))

    assert isinstance(out, list) and not isinstance(out, html.Pre)
    assert isinstance(callback.__wrapped__(None), html.P)
    assert isinstance(callback.__wrapped__(str(tmp_path / "missing")), html.Pre)
