import tomllib
from pydantic import BaseModel, Field
from loguru import logger
from .config import FileStreamConfig
from .sources import ParquetDataSource
from .portfolio import PortfolioManager, _POSITION_SIZING_REGISTRY
from .models import (
    BarEvent,
    EndOfStream,
    _EVENT_REGISTRY,
    _FILL_MODEL_REGISTRY,
)
import traceback


class SessionRunner:
    def __init__(self, config: BaseModel):
        self._config = config
        self._data_source = None
        self._portfolio_manager = None
        self._run_limit = None

    def setup(self):
        input_config = self._config.input_config
        if isinstance(self._config.input_config, FileStreamConfig):
            self._data_source = ParquetDataSource(
                input_config.source,
                _EVENT_REGISTRY[input_config.event_type],
                input_config.run_duration_m,
            )
        self._data_source.open()

        logger.info(f"Data source set up complete.")

        portfolio_config = self._config.portfolio_config
        self._portfolio_manager = PortfolioManager(
            portfolio_config, _FILL_MODEL_REGISTRY[portfolio_config.fill_model], _POSITION_SIZING_REGISTRY[portfolio_config.position_sizer]
        )
        self._portfolio_manager.setup()
        logger.info(f"Portfolio manager set up complete.")

    def run(self):
        try:
            self.setup()
        except Exception as e:
            logger.error(f"SessionRunner setup failed:\n{traceback.print_exc()}")
            return 1

        try:
            while True:
                event = self._data_source.next()
                logger.debug(f"[ EVENT ] {event}")
                self._portfolio_manager.on_event(event)
        except EndOfStream as e:
            logger.info(f"Data source iteration complete: reason={e}")

        try:
            self.cleanup()
        except Exception as e:
            logger.error(f"SessionRunner cleanup failed.")
            return 1

        return 0

    def cleanup(self):

        self._portfolio_manager.cleanup()
        self._data_source.close()
