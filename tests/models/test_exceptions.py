import pytest

from quantitative_data_pipeline.models import EndOfStream


def test_end_of_stream_carries_its_reason():
    exc = EndOfStream("file_exhausted")

    assert exc.reason == "file_exhausted"
    assert str(exc) == "file_exhausted"


def test_end_of_stream_is_a_regular_exception_not_stop_iteration():
    # StopIteration would be silently converted to RuntimeError inside generators.
    assert issubclass(EndOfStream, Exception)
    assert not issubclass(EndOfStream, StopIteration)


def test_end_of_stream_can_be_caught_by_type():
    with pytest.raises(EndOfStream, match="duration_limit_exceeded"):
        raise EndOfStream("duration_limit_exceeded")
