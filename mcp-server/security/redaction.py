import re


REDACTED = "[REDACTED]"


PATTERNS = [

    # Private keys
    (
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
            r"[\s\S]*?"
            r"(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"
        ),
        REDACTED
    ),

    # Authorization credentials
    (
        re.compile(
            r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+"
        ),
        r"\1 [REDACTED]"
    ),

    # Database and other URI credentials
    (
        re.compile(
            r"(?i)([a-z][a-z0-9+.-]*://)"
            r"[^/\s@]+:[^/\s@]+@"
        ),
        r"\1[REDACTED]@"
    ),

    # AWS access key IDs
    (
        re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
        REDACTED
    ),

    # JWT tokens
    (
        re.compile(
            r"\beyJ[A-Za-z0-9_-]+\."
            r"[A-Za-z0-9_-]+\."
            r"[A-Za-z0-9_-]+"
        ),
        REDACTED
    ),

    # Passwords, tokens, API keys and secrets
    (
        re.compile(
            r"""(?ix)
            (
                \b[\w.-]*
                (?:
                    password|passwd|pwd|
                    secret|token|api[_-]?key|
                    access[_-]?key|authorization|
                    database[_-]?url
                )
                \b["']?\s*[:=]\s*
            )
            (?:
                "[^"\r\n]*" |
                '[^'\r\n]*' |
                [^\s,;}\]]+
            )
            """
        ),
        r"\1[REDACTED]"
    ),

    # Email addresses
    (
        re.compile(
            r"\b[A-Za-z0-9._%+-]+@"
            r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
        ),
        "[REDACTED_EMAIL]"
    )
]


def redact_text(value: str) -> str:

    if not isinstance(value, str):
        return value

    for pattern, replacement in PATTERNS:
        value = pattern.sub(replacement, value)

    return value


def redact_data(value):

    if isinstance(value, str):
        return redact_text(value)

    if isinstance(value, dict):
        return {
            key: redact_data(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            redact_data(item)
            for item in value
        ]

    return value
