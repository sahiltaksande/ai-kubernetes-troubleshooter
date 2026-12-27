from google.genai.errors import APIError


def classify_provider_error(error: BaseException):

    if not isinstance(error, APIError):
        return None

    code = getattr(error, "code", None)

    if code == 429:
        return (
            "rate_limited",
            "AI provider rate limit or quota exceeded."
        )

    if code in (401, 403):
        return (
            "provider_access_denied",
            "AI provider authentication or access denied."
        )

    if code in (400, 404):
        return (
            "provider_request_failed",
            "AI provider rejected the request."
        )

    if isinstance(code, int) and 500 <= code <= 599:
        return (
            "provider_unavailable",
            "AI provider returned a server error."
        )

    return (
        "provider_failed",
        "AI provider request failed."
    )
