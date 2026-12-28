from dataclasses import dataclass
from typing import Protocol

from agents.evaluation.judge_input import (
    PreparedJudgeInput,
)

from agents.evaluation.settings import (
    JudgeSettings,
)


@dataclass(frozen=True)
class JudgeProviderResponse:

    text: str

    finish_reason: str | None

    input_tokens: int | None

    output_tokens: int | None

    thinking_tokens: int | None

    total_tokens: int | None


class JudgeProvider(Protocol):

    async def generate(
        self,
        prepared: PreparedJudgeInput,
        settings: JudgeSettings,
    ) -> JudgeProviderResponse:

        ...


class JudgeProviderError(RuntimeError):

    def __init__(self, code: str):

        self.code = code

        super().__init__(code)
