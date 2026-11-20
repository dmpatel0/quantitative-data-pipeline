from .session import SessionRunner
from .config import PipelineConfig
import tomllib
import argparse
import sys
from pathlib import Path
from loguru import logger

LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)
FILE_LOG_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
    "{name}:{function}:{line} - {message}"
)


def init_logging(level: str = "INFO", log_dir: str | Path | None = "logs") -> None:
    """Configure loguru: a console sink plus an optional rotating file sink.

    Pass log_dir=None to disable file logging.
    """
    logger.remove()  # drop loguru's default stderr handler so we don't log twice

    logger.add(sys.stderr, level=level.upper(), format=LOG_FORMAT, colorize=True)

    if log_dir is not None:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_path / "session_{time:YYYYMMDD_HHmmss}.log",
            level="TRACE",  # file keeps full detail even if console is quieter
            format=FILE_LOG_FORMAT,
            rotation="50 MB",
            retention=10,
            compression="zip",
            enqueue=True,  # thread/process-safe, non-blocking writes
            backtrace=True,
            diagnose=False,  # don't dump variable values into log files
        )

    # Route uncaught exceptions through the logger
    def _excepthook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        logger.opt(exception=(exc_type, exc, tb)).critical("Uncaught exception")

    sys.excepthook = _excepthook


def process_args():
    parser = argparse.ArgumentParser(description="Run a simulated trading session.")

    parser.add_argument(
        "-c", "--config", required=True, help="The session config file.", type=str
    )
    parser.add_argument(
        "-l", "--log-level", help="The log level for the run.", type=str, default="INFO"
    )

    return parser.parse_args()


def main():

    args = process_args()

    init_logging(level=args.log_level)

    logger.info("Loading config from {}", args.config)

    with open(args.config, "rb") as conf:
        conf_bin = tomllib.load(conf)

    config = PipelineConfig.model_validate(conf_bin)

    runner = SessionRunner(config)
    exit_code = runner.run()

    logger.info(f"Session finished with exit_code {exit_code}")


if __name__ == "__main__":
    main()
