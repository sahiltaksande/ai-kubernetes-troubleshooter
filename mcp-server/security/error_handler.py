import logging
from functools import wraps

import httpx
from mcp.server.mcpserver.exceptions import ToolError
from kubernetes.client.exceptions import ApiException


logger = logging.getLogger("ai-sre.security")


def classify_error(error: Exception) -> str:

    if isinstance(error, ApiException):

        messages = {
            401: "Kubernetes authentication failed.",
            403: "Kubernetes permission denied.",
            404: "Requested Kubernetes resource not found.",
            429: "Kubernetes API rate limit exceeded."
        }

        return messages.get(
            error.status,
            "Kubernetes API request failed."
        )

    if isinstance(error, httpx.TimeoutException):
        return "Observability API request timed out."

    if isinstance(error, httpx.ConnectError):
        return "Observability service is unreachable."

    if isinstance(error, httpx.HTTPStatusError):

        messages = {
            401: "Observability API authentication failed.",
            403: "Observability API permission denied.",
            404: "Observability API resource not found.",
            429: "Observability API rate limit exceeded."
        }

        return messages.get(
            error.response.status_code,
            "Observability API request failed."
        )

    if isinstance(error, httpx.RequestError):
        return "Observability API communication failed."

    return "Diagnostic tool execution failed."


def safe_tool(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        try:
            return func(*args, **kwargs)

        except Exception as error:

            message = classify_error(error)

            logger.warning(
                "Tool=%s ErrorType=%s Message=%s",
                func.__name__,
                type(error).__name__,
                message
            )

            raise ToolError(message) from None

    return wrapper
