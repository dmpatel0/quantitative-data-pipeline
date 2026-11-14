import tomllib
from pydantic import BaseModel, Field
from loguru import logger

class SessionRunner:

    def __init__(self, config: BaseModel):
        self._config = config

    def setup(self):
        pass

    def run(self):
        self.setup()

        