from pydantic import BaseModel, Field
from typing import Literal, Union, List

EventTypeName = Literal["BarEvent"]

class LiveStreamConfig(BaseModel):
    pass

class FileStreamConfig(BaseModel):
    source: str
    event_type: EventTypeName
    run_duration_m: float = Field(default=1.0, gt=0.0)

class StrategyConfig(BaseModel):
    id: str
    ticker: List[str]

class PortfolioConfig(BaseModel):
    starting_capital: float = Field(default=1000.00, gt=0.0)
    strategies: List[StrategyConfig]

class PipelineConfig(BaseModel):
    input_config: Union[FileStreamConfig, LiveStreamConfig]