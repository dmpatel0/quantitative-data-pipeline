import pytest
from pydantic import ValidationError

from quantitative_data_pipeline.config.config import FileStreamConfig, PipelineConfig


def test_file_stream_config_parses_from_dict():
    config = PipelineConfig.model_validate({"input_config": {"source": "data/bars.parquet", "event_type": "BarEvent"}})

    assert isinstance(config.input_config, FileStreamConfig)
    assert config.input_config.source == "data/bars.parquet"


def test_run_duration_defaults_to_one_minute():
    assert FileStreamConfig(source="x", event_type="BarEvent").run_duration_m == 1.0


@pytest.mark.parametrize("duration", [0, -1.0])
def test_run_duration_must_be_positive(duration):
    with pytest.raises(ValidationError):
        FileStreamConfig(source="x", event_type="BarEvent", run_duration_m=duration)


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
