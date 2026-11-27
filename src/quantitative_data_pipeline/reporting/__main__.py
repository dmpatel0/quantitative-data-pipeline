"""CLI: `python -m quantitative_data_pipeline.reporting {report,serve}`."""

import argparse
import sys
from pathlib import Path

from . import generate_report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="reporting", description="Run reports.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--logs-root", default="logs", help="Directory holding the runs."
        )
        p.add_argument("--run-dir", help="A specific run (default: the latest).")
        p.add_argument(
            "--market-data", help="Input bars parquet, if not recorded in run.json."
        )

    common(sub.add_parser("report", help="Write report/ into a run directory."))
    serve = sub.add_parser("serve", help="Start the Dash app.")
    common(serve)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8050)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command == "report":
        path = generate_report(
            args.run_dir, logs_root=args.logs_root, market_data=args.market_data
        )
        print(path)
        return 0

    from .app import create_app  # needs the `reports` extra

    initial = args.run_dir
    if initial is None and not any(Path(args.logs_root).glob("*/run.json")):
        print(f"No completed runs under {args.logs_root}; starting with an empty list.")
    app = create_app(args.logs_root, initial, args.market_data)
    app.run(host=args.host, port=args.port, debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
