from abc import ABC, abstractmethod
from typing import Any


class Channel(ABC):
    @abstractmethod
    def send(self, message: Any) -> None: ...

    @abstractmethod
    def recv(self) -> Any: ...
