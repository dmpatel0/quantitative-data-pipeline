from pydantic import BaseModel, Field
from typing import Annotated, Literal, Union, List

EventTypeName = Literal["BarEvent"]


class LiveStreamConfig(BaseModel):
    pass


class FileStreamConfig(BaseModel):
    source: str
    event_type: EventTypeName
    run_duration_m: float = Field(default=0.0, ge=0.0)


class SimpleMovingAverageConfig(BaseModel):
    name: Literal["sma-mean-reversion"]
    id: int
    tickers: List[str]
    period: int = Field(default=50, gt=0)


StrategyConfig = Annotated[
    Union[SimpleMovingAverageConfig], Field(discriminator="name")
]


class PortfolioConfig(BaseModel):
    starting_capital: float = Field(default=1000.00, gt=0.0)
    strategies: List[StrategyConfig]
    events_buffer_maxlen: int = Field(default=200, gt=0, le=500)
    fill_model: str
    position_sizer: str
    capital_allocations: dict[int, float]


class PipelineConfig(BaseModel):
    input_config: Union[FileStreamConfig, LiveStreamConfig]
    portfolio_config: PortfolioConfig
