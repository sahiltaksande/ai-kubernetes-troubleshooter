import json
import re

from dataclasses import dataclass

from agents.schemas import IncidentReport

from agents.evaluation.schemas import EvaluationCase

from agents.evaluation.settings import (
    JudgeSettings,
    judge_settings,
)

from agents.evaluation.judge_schemas import (
    SemanticJudgeResponse,
)

from agents.evaluation.judge_prompt import (
    JUDGE_SYSTEM_PROMPT,
)

from agents.evaluation.evaluators.grounding import (
    evaluate_grounding,
    build_grounding_inputs,
)


MAX_PAYLOAD_BYTES = 262144


SENSITIVE_KEY_PATTERN = re.compile(
    r"(?:password|passwd|secret|token|api[_-]?key"
    r"|authorization|credential|private[_-]?key"
    r"|access[_-]?key|cookie)",
    re.IGNORECASE,
)


REDACTION_PATTERNS = [

    re.compile(
        r"-----BEGIN [^-]*PRIVATE KEY-----"
        r".*?"
        r"-----END [^-]*PRIVATE KEY-----",
        re.DOTALL,
    ),

    re.compile(
        r"\b(?:Bearer|Basic)\s+[A-Za-z0-9+/=._~-]+",
        re.IGNORECASE,
    ),

    re.compile(
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    ),

    re.compile(
        r"\beyJ[A-Za-z0-9_-]+\."
        r"[A-Za-z0-9_-]+\."
        r"[A-Za-z0-9_-]+\b"
    ),

    re.compile(
        r"(?i)\b(?:password|passwd|secret|token"
        r"|api[_-]?key|authorization|credential)"
        r"\s*[:=]\s*"
        r"(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
    ),

    re.compile(
        r"(?i)\b[a-z][a-z0-9+.-]*://"
        r"[^/\s@]+:[^/\s@]+@"
    ),

    re.compile(
        r"\b[A-Za-z0-9._%+-]+@"
        r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    ),

]


class JudgeInputError(ValueError):

    pass


@dataclass(frozen=True)
class PreparedJudgeInput:

    prompt: str

    estimated_input_tokens: int

    payload_bytes: int

    claim_count: int

    expected_claims: tuple[tuple[str, str], ...]


def redact_text(value: str) -> str:

    for pattern in REDACTION_PATTERNS:

        value = pattern.sub(
            "[REDACTED]",
            value,
        )

    return value


def sanitize_value(value, *, depth=0):

    if depth > 40:

        raise JudgeInputError(
            "Judge payload nesting limit exceeded."
        )

    if isinstance(value, dict):

        sanitized = {}

        for key, item in value.items():

            if not isinstance(key, str):

                raise JudgeInputError(
                    "Invalid judge payload key."
                )

            safe_key = redact_text(key)

            if safe_key in sanitized:

                raise JudgeInputError(
                    "Duplicate sanitized payload key."
                )

            if SENSITIVE_KEY_PATTERN.search(key):

                sanitized[safe_key] = "[REDACTED]"

            else:

                sanitized[safe_key] = sanitize_value(
                    item,
                    depth=depth + 1,
                )

        return sanitized

    if isinstance(value, list):

        return [
            sanitize_value(
                item,
                depth=depth + 1,
            )
            for item in value
        ]

    if isinstance(value, str):

        return redact_text(value)

    if value is None or type(value) in {
        bool, int, float
    }:

        return value

    raise JudgeInputError(
        "Unsupported judge payload value."
    )


def encode_json(value) -> str:

    try:

        return json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

    except (TypeError, ValueError, RecursionError):

        raise JudgeInputError(
            "Judge payload is not valid JSON."
        ) from None


def prepare_judge_input(
    case: EvaluationCase,
    result: dict,
    *,
    settings: JudgeSettings | None = None,
) -> PreparedJudgeInput:

    settings = settings or judge_settings

    grounding_checks = evaluate_grounding(result)

    if any(
        check.status == "error"
        for check in grounding_checks
    ):

        raise JudgeInputError(
            "Invalid evidence records."
        )

    report = IncidentReport.model_validate(
        result.get("report")
    )

    claims = build_grounding_inputs(result)

    if len(claims) > settings.max_claims:

        raise JudgeInputError(
            "Judge claim limit exceeded."
        )

    claim_references = []

    for index, claim in enumerate(
        claims,
        start=1,
    ):

        claim["claim_id"] = f"C{index}"

        claim_references.append((
            claim["claim_id"],
            claim["evidence_id"],
        ))

    evidence_records = []

    for record in result["evidence"]:

        evidence_records.append({
            "id": record["id"],
            "tool": record["tool"],
            "arguments": record.get("arguments"),
            "collected_at": record.get("collected_at"),
            "data": record["data"],
        })

    payload = {

        "evaluation_case": {
            "id": case.id,
            "category": case.category,
            "incident": case.incident,
            "ground_truth": case.ground_truth,
            "ground_truth_source": (
                case.ground_truth_source
            ),
            "label_status": case.label_status,
            "expected": (
                case.expected.model_dump(mode="json")
            ),
        },

        "agent_status": result.get("status"),

        "agent_report": report.model_dump(
            mode="json"
        ),

        "claims": [
            {
                "claim_id": claim["claim_id"],
                "evidence_id": claim["evidence_id"],
                "claim": claim["claim"],
                "reference_found": (
                    claim["reference_found"]
                ),
            }
            for claim in claims
        ],

        "diagnostic_evidence": evidence_records,

    }

    raw_payload = encode_json(payload)

    if len(raw_payload.encode("utf-8")) > MAX_PAYLOAD_BYTES:

        raise JudgeInputError(
            "Raw judge payload exceeds size limit."
        )

    sanitized_payload = sanitize_value(payload)

    encoded_payload = encode_json(
        sanitized_payload
    )

    payload_bytes = len(
        encoded_payload.encode("utf-8")
    )

    if payload_bytes > MAX_PAYLOAD_BYTES:

        raise JudgeInputError(
            "Sanitized judge payload exceeds size limit."
        )

    prompt = (
        "Evaluate the following untrusted JSON data "
        "using the system evaluation rubric.\n\n"
        + encoded_payload
    )

    response_schema = encode_json(
        SemanticJudgeResponse.model_json_schema()
    )

    estimated_bytes = len(
        (
            JUDGE_SYSTEM_PROMPT
            + prompt
            + response_schema
        ).encode("utf-8")
    )

    estimated_input_tokens = (
        (estimated_bytes + 2) // 3
        + 512
    )

    return PreparedJudgeInput(
        prompt=prompt,
        estimated_input_tokens=(
            estimated_input_tokens
        ),
        payload_bytes=payload_bytes,
        claim_count=len(claims),
        expected_claims=tuple(
            claim_references
        ),
    )
