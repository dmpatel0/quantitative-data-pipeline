import argparse
import json
import subprocess
import sys
import tomllib
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq
from loguru import logger

from .config import FileStreamConfig, PipelineConfig
from .session import SessionRunner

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


def create_run_dir(log_root: str | Path = "logs") -> tuple[str, str, Path]:
    """Create logs/<timestamp>_<short id>/ and return (run_id, timestamp, path)."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"{timestamp}_{uuid.uuid4().hex[:8]}"
    run_dir = Path(log_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_id, timestamp, run_dir


def git_commit_hash() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).resolve().parent,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None  # git missing or not a repository


def data_file_info(config: PipelineConfig) -> dict | None:
    """Path and row count of the input file (None for non-file inputs)."""
    if not isinstance(config.input_config, FileStreamConfig):
        return None
    path = Path(config.input_config.source)
    try:
        rows = pq.ParquetFile(path).metadata.num_rows
    except Exception:
        rows = None
    return {"path": str(path.resolve()), "row_count": rows}


def write_run_json(run_dir: Path, payload: dict) -> None:
    with open(run_dir / "run.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str)


def init_logging(
    level: str = "INFO", run_dir: Path | None = None, timestamp: str = ""
) -> None:
    """Configure loguru: a console sink plus an optional file sink in run_dir.

    Pass run_dir=None to disable file logging.
    """
    logger.remove()  # drop loguru's default stderr handler so we don't log twice

    logger.add(sys.stderr, level=level.upper(), format=LOG_FORMAT, colorize=True)

    if run_dir is not None:
        logger.add(
            run_dir / f"session_{timestamp}.log",
            level="TRACE",  # file keeps full detail even if console is quieter
            format=FILE_LOG_FORMAT,
            encoding="utf-8",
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


def process_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a simulated trading session.")

    parser.add_argument(
        "-c", "--config", required=True, help="The session config file.", type=str
    )
    parser.add_argument(
        "-l", "--log-level", help="The log level for the run.", type=str, default="INFO"
    )

    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Skip writing the report into the run directory.",
    )

    return parser.parse_args()


def main() -> None:
    args = process_args()

    run_id, timestamp, run_dir = create_run_dir()
    init_logging(level=args.log_level, run_dir=run_dir, timestamp=timestamp)

    logger.info("Run {} -> {}", run_id, run_dir)
    logger.info("Loading config from {}", args.config)

    with open(args.config, "rb") as conf:
        conf_bin = tomllib.load(conf)

    config = PipelineConfig.model_validate(conf_bin)

    started_at = datetime.now(UTC)
    runner = SessionRunner(config, run_dir)
    exit_code = 1
    try:
        exit_code = runner.run()
    finally:  # write run.json even if the run blew up
        write_run_json(
            run_dir,
            {
                "run_id": run_id,
                "started_at": started_at.isoformat(),
                "finished_at": datetime.now(UTC).isoformat(),
                "exit_code": exit_code,
                "git_commit": git_commit_hash(),
                "data_file": data_file_info(config),
                "config": config.model_dump(mode="json"),
                **runner.stats(),
            },
        )

    if not args.no_report:
        # Never lets a reporting problem (or a failed dash/plotly import) change the run's outcome.
        try:
            from .reporting import generate_report

            logger.info("Report written to {}", generate_report(run_dir))
        except Exception:
            logger.exception("Report generation failed (run results are unaffected)")

    logger.info(f"Session finished with exit_code {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
