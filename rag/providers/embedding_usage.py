def extract_embedding_input_tokens(
    response,
) -> int | None:

    usage = getattr(
        response,
        "usage_metadata",
        None,
    )

    if usage is None:
        return None

    tokens = getattr(
        usage,
        "prompt_token_count",
        None,
    )

    if type(tokens) is not int or tokens < 0:
        return None

    return tokens
