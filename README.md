# quantitative-data-pipeline
An end-to-end event driven market data pipeline with live/replay parity.

## Reports

Every run writes `logs/<run_id>/report/{report.html,metrics.json}` when it finishes
(skip with `--no-report`). `report.html` is self-contained and opens offline.

```
uv sync                                                   # installs everything, incl. dash + plotly
uv run python -m quantitative_data_pipeline.reporting report            # (re)build the latest run's report
uv run python -m quantitative_data_pipeline.reporting report --run-dir logs/<run_id> --market-data data/x.parquet
uv run python -m quantitative_data_pipeline.reporting serve             # Dash app on 127.0.0.1:8050
```

The buy-and-hold benchmark needs the input bars: they are looked up from
`--market-data`, then the path recorded in `run.json`. If neither exists the
report is still built, without the benchmark. Design: `docs/reporting-plan.md`.
