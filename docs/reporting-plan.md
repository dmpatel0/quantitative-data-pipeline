# Run Reports — Plan (Dash)

Turn the Parquet files `ResultsWriter` leaves in `logs/<run_id>/` into a report.
Two outputs, sharing one set of Python code:

1. **Static report, written at the end of every run**: `logs/<run_id>/report/`
   holds `metrics.json` and a self-contained `report.html` (Plotly). No server
   needed to open it.
2. **Dash app, started on demand**: browse any run in `logs/` (latest by
   default), interactive charts and tables, later multi-run comparison.

Why both: a Dash app is a long-running server, so `main()` can't "generate" it
into the run dir, and it must not block the end of a run. The static file covers
"report in the log dir"; Dash covers interactive exploration. Both use the same
figure functions, so there is no duplicated chart code.

## Diagram

```mermaid
flowchart TD
    subgraph RUN["Pipeline run (__main__.main)"]
        SR[SessionRunner.run] --> RW[ResultsWriter]
        RW --> PQ[("logs/&lt;run_id&gt;/<br/>equity · fills · orders · signals .parquet")]
        SR --> RJ[("run.json<br/>config · data_file · exit_code · git")]
        RJ --> HOOK{"--no-report?"}
        HOOK -- no --> GR["generate_report(run_dir)<br/>try/except: never fails the run"]
    end

    subgraph MD["Market data (optional)"]
        OV["--market-data override"] --> LP
        DF["run.json → data_file.path"] --> LP
        DB["Database (later)"] -.-> LP
        LP["load_prices(symbols, start_ns, end_ns)"] --> PR{"found?"}
        PR -- yes --> PRICES[prices DataFrame]
        PR -- no --> NONE["None → benchmark / price items show n/a"]
    end

    subgraph PKG["reporting/ package"]
        RUNS["runs.py<br/>find_latest_run · load_run"] --> ART[RunArtifacts]
        ART --> SUM["summary.py<br/>compute_metrics (uses metrics/core.py)<br/>bar equity + drawdown"]
        PRICES --> SUM
        NONE --> SUM
        SUM --> FIG["figures.py<br/>Plotly figures (no Dash imports)"]
    end

    PQ --> RUNS
    RJ --> RUNS
    RJ --> DF
    GR --> RUNS

    FIG --> STATIC[("logs/&lt;run_id&gt;/report/<br/>metrics.json · report.html")]
    GR --> STATIC

    subgraph APP["On demand: python -m ...reporting serve"]
        DASH["app.py (Dash, 127.0.0.1:8050)<br/>run dropdown, latest by default"]
    end
    DASH -->|selected run| RUNS
    STATIC -.->|reuse metrics.json| DASH
    FIG --> DASH
```

## Constraints

- `generate_report(run_dir)` is called at the end of `main()`, never blocks,
  and never changes the run's exit code.
- Default run: latest under `logs/`; any run can be given explicitly.
- Market data (input bars) may be missing (`data/` is gitignored) or, later, in
  a database. A missing source removes benchmark/price items; it never fails
  the report.
- Metrics are computed only in `metrics/core.py`; the report only displays them.
- The core pipeline doesn't require Dash: reporting dependencies are an
  optional extra and imported lazily.

## Layout

```
src/quantitative_data_pipeline/reporting/
├── __init__.py       # generate_report, find_latest_run
├── __main__.py       # CLI: `report` and `serve` subcommands
├── runs.py           # list_runs, find_latest_run, load_run -> RunArtifacts
├── market_data.py    # load_prices(...)
├── summary.py        # compute_metrics(...) -> dict, per-bar equity + drawdown
├── figures.py        # Plotly: equity_figure, drawdown_figure, fills_table
└── app.py            # Dash app: run picker + layout built from figures.py
```

## Data flow

```
logs/<run_id>/{run.json, equity, fills, orders, signals .parquet}
      │  runs.load_run
      ▼
RunArtifacts ──► market_data.load_prices ──► prices | None
      │
      ▼  summary.compute_metrics / summary.bar_equity
metrics dict + per-bar equity/drawdown
      │
      ├─► generate_report: report/metrics.json + report/report.html
      └─► app.py: same figures, rendered live for the selected run
```

## Public API

```python
def generate_report(
    run_dir: str | Path | None = None,     # None -> latest run under logs_root
    *,
    logs_root: str | Path = "logs",
    market_data: str | Path | None = None, # override path to input bars
) -> Path:                                  # run_dir / "report" / "report.html"

def find_latest_run(logs_root: str | Path = "logs") -> Path
```

`find_latest_run` sorts by directory name (`YYYYMMDD_HHMMSS_<hex>` is time
order) and skips dirs without `run.json`, i.e. runs still in progress or that
crashed before writing it.

### Hook in `__main__.py` (pipeline)

After `write_run_json(...)`, before `sys.exit`:

```python
if not args.no_report:
    try:
        from .reporting import generate_report

        logger.info("Report written to {}", generate_report(run_dir))
    except Exception:
        logger.exception("Report generation failed (run results are unaffected)")
```

The `ImportError` from a missing extra is caught by the same block. Reports are
also generated for failed runs; the header shows the exit code.

### CLI

```
uv run python -m quantitative_data_pipeline.reporting report                 # latest run
uv run python -m quantitative_data_pipeline.reporting report --run-dir logs/<id> --market-data data/x.parquet
uv run python -m quantitative_data_pipeline.reporting serve                  # Dash on 127.0.0.1:8050
uv run python -m quantitative_data_pipeline.reporting serve --run-dir logs/<id> --port 8051
```

## Market data (`market_data.py`)

The run outputs contain fills but not the bars traded on. Buy-and-hold, price
charts with fill markers, and time in market need those bars.

```python
def load_prices(
    run_info: dict, symbols: list[str], start_ns: int, end_ns: int,
    override: str | Path | None = None,
) -> pd.DataFrame | None:   # ts, symbol, open, high, low, close, volume
```

Lookup order, each attempt logged: `override` → `run.json → data_file.path` →
`None`. Reads with DuckDB, filtered to the run's symbols and window. The
`(symbols, start_ns, end_ns)` signature is the seam: a database version later
answers the same call with `WHERE symbol IN (...) AND ts BETWEEN ...`.

The source actually used (or "unavailable" plus the paths tried) is shown in
the report header.

## Metrics (`summary.py`)

```python
def compute_metrics(art: RunArtifacts, prices: pd.DataFrame | None) -> dict
```

A flat dict; each entry computed through `_safe(fn)`, which returns `None` and
logs on any exception (including `NotImplementedError`), so one broken metric
never breaks the report. The figures render `None` as "n/a".

v1 metrics: total return, annualized return, annualized Sharpe
(`return_period=1`), max drawdown, total fees, fill count, buy-and-hold return
(last close / first close − 1, only with prices). `periods_per_year` is
inferred from the median bar spacing and written into `metrics.json` so the
annualization assumption is visible.

## Figures and app

`figures.py` holds pure functions `(data) -> plotly Figure` (or table data),
with no Dash imports, so they're used by both the static HTML and the app.

v1 content, one view:
- Header: run ID, exit code, start/finish, git commit, market data source.
- KPI row.
- Equity per bar (buy-and-hold overlay if prices loaded).
- Drawdown (`equity / equity.cummax() - 1`).
- Fills table.

`app.py`: `create_app(logs_root, initial_run=None) -> Dash`. A dropdown lists
runs (newest first); one callback loads the selected run and returns figures.
Loaded runs are cached in memory (`functools.lru_cache` keyed on run dir). If
`report/metrics.json` exists it is reused instead of recomputed. Binds to
`127.0.0.1` by default with `debug=False`.

Static HTML: `figures` are combined into one page with Plotly's `write_html`
and plotly.js embedded (≈4 MB per report, works offline). Switch to
`include_plotlyjs="cdn"` if the size matters more than offline viewing.

## Dependencies

```toml
[project.optional-dependencies]
reports = ["dash", "plotly"]   # pin versions when implementing
```

Install with `uv sync --extra reports`.

## Testing

- `runs`: latest-run selection, skipping dirs without `run.json`, empty Parquet
  tables (run with no fills).
- `market_data`: override → `run.json` path → `None`; symbol/window filter.
- `summary`: metrics dict on a small fixture; a metric that raises becomes
  `None`; `periods_per_year` inference.
- `generate_report` end-to-end on a fixture run dir (writes both files).
- `app`: `create_app` builds and the callback returns figures for a fixture
  run (call the function directly; no browser).

## Implementation order

1. `runs.py` + tests.
2. `market_data.py` + tests.
3. `summary.py` + tests.
4. `figures.py`, then `generate_report` (static HTML) + test.
5. Hook into pipeline `main()` with `--no-report`.
6. `app.py` + `serve` CLI.

## Later

- Database market data provider (same `load_prices` signature) and a DB
  reference in `run.json`.
- Config-relative path fallback and a content hash of the input file in
  `run.json` (to detect data that changed since the run).
- More views: trades/round trips, signals, costs (fees + slippage from
  `price - ref_price`), returns histogram.
- Multi-run comparison in the app (overlay equity curves, metrics table).
- Downsampling for very long 1-minute runs (keep each bucket's min/max to
  preserve drawdowns).

## Open questions upstream

- **Two definitions of total return.** `SessionRunner.stats()` uses
  `starting_capital` → final equity; `metrics.total_return` uses first → last
  recorded equity row (possibly after a fill). Pick one as canonical.
- `run.json` doesn't record bar interval or symbols traded; the report infers
  both. Recording them at write time would be more robust.
