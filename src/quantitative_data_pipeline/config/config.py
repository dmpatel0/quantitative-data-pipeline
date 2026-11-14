from pydantic import BaseModel, Field
from typing import Literal, Union

EventTypeName = Literal["BarEvent"]

class LiveStreamConfig(BaseModel):
    pass

class FileStreamConfig(BaseModel):
    source: str
    event_type: EventTypeName
    run_duration_m: float = Field(default=1.0, gt=0.0)

class PipelineConfig(BaseModel):
    input_config: Union[FileStreamConfig, LiveStreamConfig]