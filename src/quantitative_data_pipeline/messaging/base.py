from abc import ABC, abstractmethod


class Channel(ABC):
    @abstractmethod
    def send():
        pass

    @abstractmethod
    def recv():
        pass
