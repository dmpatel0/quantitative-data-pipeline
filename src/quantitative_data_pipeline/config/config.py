from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

EventTypeName = Literal["BarEvent"]


class _StrictModel(BaseModel):
    """Reject unknown keys so a typo'd option is an error, not silently ignored."""

    model_config = ConfigDict(extra="forbid")


class LiveStreamConfig(_StrictModel):
    pass


class FileStreamConfig(_StrictModel):
    source: str
    event_type: EventTypeName
    run_duration_m: float = Field(default=0.0, ge=0.0)


class SimpleMovingAverageConfig(_StrictModel):
    name: Literal["sma-mean-reversion"]
    id: int
    symbols: list[str]
    period: int = Field(default=50, gt=0)


StrategyConfig = Annotated[SimpleMovingAverageConfig, Field(discriminator="name")]


class PortfolioConfig(_StrictModel):
    starting_capital: float = Field(default=1000.00, gt=0.0)
    strategies: list[StrategyConfig]
    events_buffer_maxlen: int = Field(default=200, gt=0, le=500)
    fill_model: str
    position_sizer: str
    capital_allocations: dict[int, float]

    @model_validator(mode="after")
    def _check_consistency(self) -> "PortfolioConfig":
        ids = [s.id for s in self.strategies]
        if len(ids) != len(set(ids)):
            raise ValueError(f"strategy ids must be unique, got {ids}")

        missing = set(ids) - set(self.capital_allocations)
        if missing:
            raise ValueError(
                f"capital_allocations missing strategy ids {sorted(missing)}"
            )
        unknown = set(self.capital_allocations) - set(ids)
        if unknown:
            raise ValueError(
                f"capital_allocations has unknown strategy ids {sorted(unknown)}"
            )
        if any(a < 0 for a in self.capital_allocations.values()):
            raise ValueError("capital_allocations must be non-negative")
        total = sum(self.capital_allocations.values())
        if total > 1.0 + 1e-9:
            raise ValueError(f"capital_allocations sum to {total}, which exceeds 1.0")

        # The strategy reads its last `period` bars from a deque of this length.
        for strategy in self.strategies:
            if strategy.period > self.events_buffer_maxlen:
                raise ValueError(
                    f"strategy {strategy.id}: period={strategy.period} exceeds "
                    f"events_buffer_maxlen={self.events_buffer_maxlen}, so it could never warm up"
                )
        return self


class PipelineConfig(_StrictModel):
    input_config: FileStreamConfig | LiveStreamConfig
    portfolio_config: PortfolioConfig
