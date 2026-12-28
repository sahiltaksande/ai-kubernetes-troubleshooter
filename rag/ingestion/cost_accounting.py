from dataclasses import dataclass
from decimal import Decimal

from rag.providers.base import EmbeddingResult

from rag.providers.embedding_cost import (
    estimate_embedding_cost,
)


@dataclass
class IndexingCostAccounting:

    requests: int = 0

    known_token_requests: int = 0

    known_input_tokens: int = 0

    known_cost_requests: int = 0

    known_cost_usd: Decimal = Decimal("0")


    def record(
        self,
        result: EmbeddingResult,
    ) -> None:

        tokens = result.input_tokens

        cost = estimate_embedding_cost(
            provider=result.provider,
            model=result.model,
            input_tokens=tokens,
            attempts=result.attempts,
        )

        self.requests += 1

        if (
            type(tokens) is int
            and tokens >= 0
            and type(result.attempts) is int
            and result.attempts == 1
        ):

            self.known_token_requests += 1

            self.known_input_tokens += tokens

        if cost is not None:

            self.known_cost_requests += 1

            self.known_cost_usd += Decimal(str(cost))


    def summary(self) -> dict:

        unknown_token_requests = (
            self.requests
            - self.known_token_requests
        )

        unknown_cost_requests = (
            self.requests
            - self.known_cost_requests
        )

        usage_complete = (
            unknown_token_requests == 0
        )

        cost_complete = (
            unknown_cost_requests == 0
        )

        if self.requests == 0:

            status = "no_usage"

        elif cost_complete:

            status = "estimated"

        elif self.known_cost_requests > 0:

            status = "partial"

        else:

            status = "unknown"

        return {
            "status": status,

            "currency": "USD",

            "basis": "standard_text_list_price",

            "embedding_requests": self.requests,

            "known_token_requests":
                self.known_token_requests,

            "unknown_token_requests":
                unknown_token_requests,

            "known_input_tokens":
                self.known_input_tokens,

            "total_input_tokens": (
                self.known_input_tokens
                if usage_complete
                else None
            ),

            "usage_complete": usage_complete,

            "known_cost_requests":
                self.known_cost_requests,

            "unknown_cost_requests":
                unknown_cost_requests,

            "known_cost_usd":
                float(self.known_cost_usd),

            "estimated_embedding_cost_usd": (
                float(self.known_cost_usd)
                if cost_complete
                else None
            ),

            "cost_complete": cost_complete,
        }
