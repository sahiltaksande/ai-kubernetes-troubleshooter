from dataclasses import dataclass


@dataclass(frozen=True)
class TokenUsage:

    input_tokens: int
    output_tokens: int
    thinking_tokens: int
    total_tokens: int


def normalize_gemini_usage(
    usage,
) -> TokenUsage | None:

    if usage is None:
        return None

    input_tokens = getattr(
        usage, "prompt_token_count", None
    )

    output_tokens = getattr(
        usage, "candidates_token_count", None
    )

    thinking_tokens = getattr(
        usage, "thoughts_token_count", None
    )

    total_tokens = getattr(
        usage, "total_token_count", None
    )

    required = (
        input_tokens,
        output_tokens,
        total_tokens,
    )

    if any(
        type(value) is not int or value < 0
        for value in required
    ):
        return None

    if thinking_tokens is None:

        if input_tokens + output_tokens != total_tokens:
            return None

        thinking_tokens = 0

    if (
        type(thinking_tokens) is not int
        or thinking_tokens < 0
    ):
        return None

    if (
        input_tokens
        + output_tokens
        + thinking_tokens
        != total_tokens
    ):
        return None

    return TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        thinking_tokens=thinking_tokens,
        total_tokens=total_tokens,
    )
