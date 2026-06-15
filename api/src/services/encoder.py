from abc import ABC, abstractmethod


class Encoder(ABC):
    @abstractmethod
    def encode(self, id: int) -> str:
        ...

    @abstractmethod
    def decode(self, code: str) -> int:
        ...


class Base62Encoder(Encoder):
    CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    BASE = len(CHARS)

    def encode(self, id: int) -> str:
        if id == 0:
            return self.CHARS[0]
        code = []
        while id > 0:
            code.append(self.CHARS[id % self.BASE])
            id //= self.BASE
        return "".join(reversed(code))

    def decode(self, code: str) -> int:
        id = 0
        for ch in code:
            id = id * self.BASE + self.CHARS.index(ch)
        return id
