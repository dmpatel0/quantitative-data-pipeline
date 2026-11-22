# Usage:
#   make run config=config/config.toml log_level=DEBUG
#   make run args="--no-report"          # any extra flags for the main app
#   make serve port=8050 logs_root=logs  # Dash app over the saved runs

config    ?= config/config.toml
log_level ?= INFO
args      ?=
host      ?= 127.0.0.1
port      ?= 8050
logs_root ?= logs

.PHONY: help run serve

help:
	@echo "Targets:"
	@echo "  make run    Run a trading session   (config, log_level, args)"
	@echo "  make serve  Serve the Dash reports  (logs_root, host, port)"
	@echo "  make help   Show this message"
	@echo ""
	@echo "Examples:"
	@echo "  make run config=config/config.toml log_level=DEBUG args=\"--no-report\""
	@echo "  make serve port=8051"

run:
	uv run trading-session -c $(config) -l $(log_level) $(args)

serve:
	uv run --extra reports python -m quantitative_data_pipeline.reporting serve \
		--logs-root $(logs_root) --host $(host) --port $(port)
