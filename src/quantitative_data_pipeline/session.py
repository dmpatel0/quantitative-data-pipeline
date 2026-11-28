from pathlib import Path
from typing import Any

from loguru import logger

from .config import FileStreamConfig, PipelineConfig
from .models import (
    _EVENT_REGISTRY,
    _FILL_MODEL_REGISTRY,
    EndOfStream,
)
from .portfolio import _POSITION_SIZING_REGISTRY, PortfolioManager
from .sources import ParquetDataSource
from .sources.results_writer import ResultsWriter


class SessionRunner:
    def __init__(self, config: PipelineConfig, run_dir: Path):
        self._config = config
        self._run_dir = Path(run_dir)
        self._data_source: ParquetDataSource | None = None
        self._results_writer: ResultsWriter | None = None
        self._portfolio_manager: PortfolioManager | None = None
        self._events_processed = 0

    def stats(self) -> dict:
        """Headline numbers for run.json. Safe to call even if setup failed."""
        start = self._config.portfolio_config.starting_capital
        counts = self._results_writer.counts if self._results_writer else {}
        final = (
            self._portfolio_manager.portfolio.equity
            if self._portfolio_manager
            else start
        )
        return {
            "counts": {
                "events": self._events_processed,
                "orders": counts.get("orders", 0),
                "fills": counts.get("fills", 0),
            },
            "results": {
                "start_equity": start,
                "final_equity": final,
                "total_return": (final - start) / start,  # fraction, like metrics.json
            },
        }

    def setup(self):
        self._results_writer = ResultsWriter(self._run_dir)

        input_config = self._config.input_config
        if not isinstance(input_config, FileStreamConfig):
            raise NotImplementedError(
                f"Unsupported input config: {type(input_config).__name__}"
            )

        self._data_source = ParquetDataSource(
            input_config.source,
            _EVENT_REGISTRY[input_config.event_type],
            input_config.run_duration_m,
        )
        self._data_source.open()

        logger.info("Data source set up complete.")

        portfolio_config = self._config.portfolio_config
        self._portfolio_manager = PortfolioManager(
            portfolio_config,
            _FILL_MODEL_REGISTRY[portfolio_config.fill_model],
            _POSITION_SIZING_REGISTRY[portfolio_config.position_sizer],
        )
        self._portfolio_manager.setup()
        logger.info("Portfolio manager set up complete.")

    def run(self) -> int:
        try:
            self.setup()
        except Exception:
            logger.exception("SessionRunner setup failed")
            self.cleanup()  # release whatever setup managed to open
            return 1

        exit_code = 0
        try:
            while True:
                event = self._data_source.next()
                logger.debug("[ EVENT ] {}", event)
                event_results: dict[str, Any] = self._portfolio_manager.on_event(event)
                self._events_processed += 1
                self._record_results(event, event_results)
        except EndOfStream as e:
            logger.info(f"Data source iteration complete: reason={e}")
        except Exception:
            logger.exception("Run aborted by an unexpected error")
            exit_code = 1
        finally:
            # Always runs, so Parquet footers are written even after a crash.
            if not self.cleanup():
                exit_code = 1

        return exit_code

    def _record_results(self, event, event_results: dict[str, Any]) -> None:
        """Map on_event's return values onto the ResultsWriter table schemas."""
        orders_rows = [
            {
                "order_id": o.id,
                "ts_created": o.created_ts,
                "symbol": o.symbol,
                "side": o.side.name,
                "qty": o.qty,
            }
            for o in event_results["orders"]
        ]
        fills_rows = [
            {
                "ts": f.ts,
                "fill_id": f.fill_id,
                "order_id": f.order_id,
                "symbol": f.symbol,
                "side": f.side.name,
                "qty": f.qty,
                "price": f.price,
                "ref_price": f.ref_price,
                "fee": f.fee,
            }
            for f in event_results["fills"]
        ]
        signals_rows = [
            {
                "ts": s.ts,
                "strategy_id": s.strategy_id,
                "symbol": s.symbol,
                "target": s.target.name,
            }
            for s in event_results["signals"]
        ]
        portfolio = event_results["equity"]
        equity_row = {
            "ts": event.ts,
            "cash": portfolio.capital,
            "positions": portfolio.equity
            - portfolio.capital,  # market value of holdings
            "equity": portfolio.equity,
        }

        for row in orders_rows:
            self._results_writer.record("orders", row)
        for row in fills_rows:
            self._results_writer.record("fills", row)
        for row in signals_rows:
            self._results_writer.record("signals", row)

        self._results_writer.record("equity", equity_row)

    def cleanup(self) -> bool:
        """Release everything; each step is isolated so one failure can't skip the rest.

        Safe to call after a partial setup. Returns True if every step succeeded.
        """
        ok = True
        steps = [
            ("portfolio manager cleanup", self._portfolio_manager, "cleanup"),
            ("data source close", self._data_source, "close"),
            ("results writer close", self._results_writer, "close"),  # writes footers
        ]
        for label, obj, method in steps:
            if obj is None:
                continue
            try:
                getattr(obj, method)()
            except Exception:
                logger.exception(f"SessionRunner {label} failed")
                ok = False

        if ok:
            logger.info("Cleanup complete")
        return ok
