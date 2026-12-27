from abc import ABC, abstractmethod
from dataclasses import dataclass


class EmbeddingError(RuntimeError):

    def __init__(
        self,
        message: str,
        *,
        code: str = "embedding_failed",
        attempts: int = 0,
    ):

        super().__init__(message)

        self.code = code
        self.attempts = attempts


@dataclass(frozen=True)
class EmbeddingResult:

    provider: str

    model: str

    dimensions: int

    vector: tuple[float, ...]

    input_characters: int

    input_tokens: int | None

    latency_ms: float

    attempts: int


class EmbeddingProvider(ABC):

    @abstractmethod
    def embed(
        self,
        text: str,
    ) -> EmbeddingResult:

        raise NotImplementedError

    @abstractmethod
    def close(self) -> None:

        raise NotImplementedError

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):

        self.close()
