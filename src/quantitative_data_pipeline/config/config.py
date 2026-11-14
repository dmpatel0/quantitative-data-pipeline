from pydantic import BaseModel, Field
from typing import Union

class LiveStreamConfig(BaseModel):
    pass

class FileStreamConfig(BaseModel):
    source: str
    run_duration_m: float = Field(default=1.0, gt=0.0)

class PipelineConfig(BaseModel):
    input_config: Union[FileStreamConfig, LiveStreamConfig]
