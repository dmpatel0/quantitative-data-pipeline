import pytest
from pydantic import ValidationError

from quantitative_data_pipeline.config.config import FileStreamConfig, PipelineConfig


def test_file_stream_config_parses_from_dict():
    config = PipelineConfig.model_validate(
        {
            "input_config": {"source": "data/bars.parquet", "event_type": "BarEvent"},
            "portfolio_config": {
                "starting_capital": 10000.0,
                "fill_model": "fixed",
                "position_sizer": "equal",
                "capital_allocations": {1: 1.0},
                "strategies": [
                    {
                        "id": 1,
                        "name": "sma-mean-reversion",
                        "symbols": ["AAPL"],
                        "period": 10,
                    }
                ],
            },
        }
    )

    assert isinstance(config.input_config, FileStreamConfig)
    assert config.input_config.source == "data/bars.parquet"
    assert config.portfolio_config.starting_capital == 10000.0
    assert config.portfolio_config.fill_model == "fixed"
    assert config.portfolio_config.position_sizer == "equal"
    assert config.portfolio_config.capital_allocations == {1: 1.0}
    assert config.portfolio_config.strategies[0].period == 10


def test_run_duration_defaults_to_no_limit():
    # 0 means "no duration limit" (see ParquetDataSource).
    assert FileStreamConfig(source="x", event_type="BarEvent").run_duration_m == 0.0


def test_run_duration_zero_is_allowed():
    config = FileStreamConfig(source="x", event_type="BarEvent", run_duration_m=0)
    assert config.run_duration_m == 0.0


def test_run_duration_must_not_be_negative():
    with pytest.raises(ValidationError):
        FileStreamConfig(source="x", event_type="BarEvent", run_duration_m=-1.0)


def test_input_config_is_required():
    with pytest.raises(ValidationError):
        PipelineConfig.model_validate({})


def test_file_stream_requires_source():
    with pytest.raises(ValidationError):
        FileStreamConfig()


@pytest.mark.parametrize("event_type", ["QuoteEvent", "TickEvent", "bar", ""])
def test_unsupported_event_type_is_rejected(event_type):
    with pytest.raises(ValidationError, match="event_type"):
        FileStreamConfig(source="x", event_type=event_type)


def test_event_type_is_required():
    with pytest.raises(ValidationError, match="event_type"):
        FileStreamConfig(source="x")
