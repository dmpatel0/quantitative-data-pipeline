# Run Reports — Plan

Generate a static, interactive report for a backtest run from the Parquet files
`ResultsWriter` leaves in `logs/<run_id>/`, using
[Observable Framework](https://observablehq.com/framework/). The report is written
into the same run directory (`logs/<run_id>/report/`).

## v1 scope (build this first)

The rest of this document is the target design. v1 is the smallest slice that
keeps the same seams, so nothing gets rewritten later.

```
reports/                                  # Observable project
├── package.json, observablehq.config.js
└── src/index.md                          # the only page; no data loaders
src/quantitative_data_pipeline/reporting/
├── __init__.py                           # find_latest_run, generate_report
└── __main__.py                           # --run-dir, --market-data
```

- **Market data:** one function, no Protocol or DB stub:
  `load_prices(run_info, symbols, start_ns, end_ns, override=None) -> DataFrame | None`.
  Tries `override`, then `run.json → data_file.path`; otherwise `None`. Keep the
  `(symbols, window)` signature: it is the seam the DB version replaces.
- **Metrics:** a plain `dict` built in `generate_report`, each value wrapped in
  `_safe(fn)` → `None` on any exception (logged). No registry or status codes;
  the page shows `n/a` for `null`. Metrics: total return, annualized return,
  annualized Sharpe, max drawdown, fee total, fill count, and buy-and-hold
  return if prices loaded. `periods_per_year` comes from median bar spacing.
- **Build:** no data loaders. Copy `reports/` to a temp dir, write
  `metrics.json`, `run.json`, `equity.parquet` (per bar, with drawdown) and
  `fills.parquet` into its `src/data/`, run `npm run build` with the output dir
  set to `run_dir/report`. The page reads them with `FileAttachment`. The temp
  copy also avoids the loader-cache problem described below.
- **Page:** run header (ID, exit code, commit, data source used), KPI row,
  equity chart (with buy-and-hold if available), drawdown chart, fills table.
- **Hook:** `try: generate_report(run_dir) except: log` at the end of `main()`,
  plus `--no-report`.
- **Tests:** `find_latest_run`, the metrics dict (including a metric that
  raises), and `load_prices` fallbacks. No Node test.

Deferred to later: the bundle/registry split, `MetricContext`, status codes,
the config-relative path fallback, row-count check, the DB provider, extra pages,
downsampling, `--serve`, and the `run-report` script entry.

## Goals

- One Python call, `generate_report(run_dir)`, usable at the end of `main()` and
  from a standalone CLI (latest run by default, or a given run).
- Python stays the single source of truth for metrics (`metrics/core.py`). The
  Observable pages only display numbers; they never recompute them in JS.
- Market data (needed for benchmark and price charts) is optional and pluggable:
  a Parquet file today, a database later. A missing data source degrades the
  report; it never fails it.
- A failed report never changes the run's exit code.

## Non-goals (for now)

- Comparing several runs on one page (the layout below leaves room for it).
- Hosting or sharing reports anywhere.
- Live / streaming dashboards.

## Layout

Two folders: the Observable project (Node) at the repo root, and the Python glue
inside the package. They are named differently on purpose so imports and paths
can't be confused.

```
reports/                                 # Observable Framework project (Node)
├── PLAN.md
├── package.json                         # pins @observablehq/framework
├── package-lock.json
├── observablehq.config.js               # root, pages, output dir from env
└── src/
    ├── index.md                         # Overview: KPIs, run metadata, config
    ├── performance.md                   # equity, drawdown, returns distribution
    ├── trades.md                        # fills, orders, signals, (later) round trips
    ├── costs.md                         # fees + slippage, gross vs net (later)
    ├── components/
    │   ├── kpi.js                       # stat tile; renders "n/a" for missing metrics
    │   └── charts.js                    # equityChart, drawdownChart, priceWithFills
    └── data/                            # data loaders: read the staged bundle only
        ├── run.json.py
        ├── metrics.json.py
        ├── equity.parquet.py
        ├── drawdown.parquet.py
        ├── fills.parquet.py
        ├── orders.parquet.py
        ├── signals.parquet.py
        └── prices.parquet.py            # empty-schema file if no market data

src/quantitative_data_pipeline/reporting/   # Python glue
├── __init__.py                          # exports generate_report, find_latest_run
├── __main__.py                          # CLI: python -m quantitative_data_pipeline.reporting
├── runs.py                              # run-dir discovery + RunArtifacts loader
├── market_data.py                       # MarketDataProvider + implementations
├── bundle.py                            # computes metrics/series → staged bundle
└── build.py                             # invokes Observable build into run_dir/report
```

## Data flow

```
logs/<run_id>/{run.json, equity,fills,orders,signals.parquet}
        │
        ▼  runs.load_run(run_dir) -> RunArtifacts
        │
        ├── market_data.resolve(...) -> MarketDataProvider | None
        │
        ▼  bundle.build_bundle(artifacts, provider) -> <staging>/bundle/
        │     metrics.json  (all headline numbers, computed with metrics/core.py)
        │     equity.parquet (per-bar, via to_bar_equity), drawdown.parquet,
        │     fills/orders/signals.parquet (ts converted to UTC timestamps),
        │     prices.parquet (run symbols × run window, may be empty), run.json
        │
        ▼  build.build_site(bundle_dir, out_dir=run_dir/"report")
              copy reports/ to a temp dir → npm run build with
              QDP_BUNDLE_DIR=<bundle>, QDP_REPORT_OUT=<run_dir>/report
```

Why compute in Python and stage a bundle, rather than having the loaders read
`logs/` directly:

- The loaders become trivial copies (`cat`-like), so all logic is testable with
  pytest without Node.
- Metrics stay in one place.
- The bundle is the contract between the two halves; it can be versioned
  (`bundle_version` in `metrics.json`) and reused later for multi-run pages.

## Public API

```python
# reporting/__init__.py
def generate_report(
    run_dir: str | Path | None = None,       # None -> latest run under logs_root
    *,
    logs_root: str | Path = "logs",
    market_data: MarketDataProvider | str | Path | None = None,  # override
    open_browser: bool = False,
) -> Path:                                    # path to run_dir/report/index.html
    ...

def find_latest_run(logs_root: str | Path = "logs") -> Path: ...
```

`find_latest_run` sorts by directory name: run IDs are
`YYYYMMDD_HHMMSS_<hex>`, so name order is time order. It skips directories
without `run.json` (a run still in progress, or one that crashed before writing
it), instead of using mtime, which copying or syncing `logs/` would break.

### Hook in `__main__.py`

After `write_run_json(...)` and before `sys.exit`:

```python
if not args.no_report:
    try:
        report = generate_report(run_dir)
        logger.info("Report written to {}", report)
    except Exception:
        logger.exception("Report generation failed (run results are unaffected)")
```

Plus a `--no-report` flag. The report runs even when `exit_code != 0`; the
overview page shows a "run failed" banner from `run.json`.

### CLI

```
uv run python -m quantitative_data_pipeline.reporting                 # latest run
uv run python -m quantitative_data_pipeline.reporting --run-dir logs/20261121_101500_ab12cd34
uv run python -m quantitative_data_pipeline.reporting --market-data data/aapl-1d-1m.parquet
uv run python -m quantitative_data_pipeline.reporting --serve        # build, then serve
```

Registered as `run-report` in `[project.scripts]`.

## Market data source (`market_data.py`)

The run outputs don't contain prices, only fills. Buy-and-hold benchmark,
price-with-fills charts and time-in-market all need the input bars, which live
in `data/` (gitignored, may not be on this machine) or, later, a database.

```python
class MarketDataProvider(Protocol):
    def bars(self, symbols: Sequence[str], start_ns: int, end_ns: int) -> pd.DataFrame:
        """Columns: ts (int64 ns UTC), symbol, open, high, low, close, volume."""
    def describe(self) -> dict: ...   # shown on the overview page (provenance)

class ParquetMarketData:   # DuckDB, filters by symbol + window (no full-file load)
class DatabaseMarketData:  # stub, raises NotImplementedError until the DB exists
```

The interface asks for *symbols × window*, not "the whole file", so the database
version drops in without changing callers.

Resolution order (first one that works wins, each attempt is logged):

1. The `market_data` argument / `--market-data` flag (path or provider).
2. `run.json → data_file.path` (absolute path recorded at run time).
3. `run.json → config.input_config.source`, resolved against the repo root
   (it is relative to the CWD of the original run, so this can miss).
4. Future: a `[reporting.market_data]` section in config pointing at the DB.
5. None → pages show "Market data unavailable: benchmark and price charts
   skipped" and which paths were tried.

Integrity check: if `run.json` recorded `data_file.row_count`, compare it with
the file found and warn on a mismatch (the file changed since the run, so the
benchmark may not match what the strategy saw).

## Metrics in the bundle

`bundle.py` holds a registry so the report keeps up as `metrics/core.py` grows:

```python
@dataclass
class MetricSpec:
    key: str; label: str; fmt: Literal["pct", "ratio", "currency", "duration", "int"]
    needs_market_data: bool
    compute: Callable[[MetricContext], float]

@dataclass
class MetricContext:
    equity: pd.DataFrame; fills: pd.DataFrame; orders: pd.DataFrame
    signals: pd.DataFrame; prices: pd.DataFrame | None
    periods_per_year: int; risk_free_rate: float
```

Each metric is computed in isolation. `NotImplementedError` → `null` with
`status: "not_implemented"`; any other exception → `null` with
`status: "error"` plus the message (logged). A spec that needs market data gets
`status: "no_market_data"` when there is none. The KPI tile renders the status, so
a page never breaks because one metric is missing.

The registry adapts the current mixed signatures (`total_return(df)` vs
`annualized_return(float, int, int)` vs `sharpe_ratio(df, period, n, rf)`) in one
place, so pages and loaders don't depend on them.

Planned coverage, mapped to the TODO list in `metrics/core.py`:

| Page | Metric | Status today |
|---|---|---|
| Overview | Total / annualized return | implemented |
| Overview | Sharpe (annualized) | implemented |
| Overview | Buy-and-hold benchmark, excess return | `benchmark_bah` stub, needs market data |
| Overview / Performance | Sortino, max drawdown + duration, Calmar | planned |
| Trades | Trade count, win rate, avg win/loss, profit factor, expectancy, holding period | planned (needs round trips from fills) |
| Trades | Turnover, time in market | planned |
| Costs | Fees + slippage (`price - ref_price`), share of gross P&L, gross vs net | planned; data already in `fills.parquet` |

`periods_per_year` is derived from the median bar spacing in `equity` (e.g. 1m
bars → 252 × 390) and written into `metrics.json`, so the annualization factor
is shown in the report, not hidden.

The drawdown series is computed in Python for the chart even before the max
drawdown metric exists (it is one line: `equity / equity.cummax() - 1`).

## Pages

- **Overview (`index.md`)**: run ID, status/exit code, start/finish, git commit,
  data provenance, config (collapsible JSON), KPI row, small equity sparkline.
- **Performance**: per-bar equity vs buy-and-hold (if available), underwater
  drawdown chart, histogram of bar returns.
- **Trades**: price per symbol with buy/sell fill markers (if market data), fills,
  orders and signals tables (searchable `Inputs.table`), signals timeline.
- **Costs**: cumulative fees and slippage over time, gross vs net equity.

Charts use Observable Plot. Timestamps are converted to UTC datetimes in the
bundle, so JS never handles int64 ns (which exceeds JS's 2^53 safe integers).

## Build mechanics and gotchas

- **Node is a runtime dependency.** `generate_report` needs `node`/`npm` on
  PATH. `build.py` checks once and raises a clear error (`npm ci` in `reports/`
  first). In `main()` this is caught and logged, so the run still succeeds.
- **Loader cache.** Framework caches loader output under
  `src/.observablehq/cache` and only invalidates it when the loader *file*
  changes, not when an env var does. Without care, every report would show the
  first run's data. Fix: `build.py` copies `reports/` (excluding `node_modules`,
  which is symlinked) to a temp dir per build. This also makes two
  concurrent builds safe.
- **Output dir.** `observablehq.config.js` sets
  `output: process.env.QDP_REPORT_OUT ?? "dist"`.
- **Viewing.** The build output uses ES modules and `fetch` of data files, so
  opening `index.html` via `file://` will not work in most browsers. View with
  `--serve` (wraps `python -m http.server` on the report dir) or
  `npx http-server`. The log line printed after a run says this.
- **Size.** 1-minute equity over long runs gets large. The bundle stores
  per-bar equity (already collapsed), and if it has more than ~200k rows it
  also writes a downsampled series for charts (keep each bucket's min/max to
  preserve drawdowns). Full-resolution tables stay Parquet.
- `reports/node_modules/`, `reports/dist/`, `reports/src/.observablehq/cache/`
  go into `.gitignore`.

## Testing

- `tests/reporting/test_runs.py`: latest-run selection (skips dirs without
  `run.json`, name ordering), loading empty Parquet tables (no fills).
- `test_market_data.py`: resolution order, missing paths → None, row-count
  mismatch warning, window/symbol filtering.
- `test_bundle.py`: metric registry statuses (implemented / not implemented /
  error / no market data), timestamp conversion, `periods_per_year` inference.
- One smoke test that runs the real Observable build on a tiny fixture run, marked
  `@pytest.mark.node` and skipped when `npm` is absent.

## Implementation order

1. `runs.py` + `find_latest_run` + tests.
2. `market_data.py` (`ParquetMarketData`, resolution chain, DB stub) + tests.
3. `bundle.py` with the metric registry wired to today's metrics + tests.
4. Observable project scaffold: config, loaders, Overview page.
5. `build.py` (temp-dir copy, env vars, Node check) + CLI.
6. Hook into `__main__.py` with `--no-report`.
7. Performance, Trades, Costs pages; extend the registry as metrics land in
   `metrics/core.py`.

## Things to fix or decide upstream

- **Two definitions of total return.** `SessionRunner.stats()` computes it from
  `starting_capital` → final equity; `metrics.total_return` uses the first →
  last *recorded* equity row (after the first event, so possibly after a fill).
  They can differ. The report will show the `metrics` version and label it;
  decide which one is canonical.
- `run.json` does not record the bar interval or the symbols traded explicitly;
  the report infers both. Adding them at write time would be more robust.
- `data_file_info` returns `None` for non-file inputs. When the DB source
  lands, record a DB reference (table/query + snapshot id) there so step 4 of
  the resolution order has something to use.
