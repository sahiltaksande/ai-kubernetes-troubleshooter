import math
import re

from uuid import uuid4

from agents.evaluation.runner import EvaluationRun


CHECK_SCORE_NAMES = {
    "tool_coverage":
        "evaluation.tool_coverage",

    "incident_classification":
        "evaluation.incident_classification",

    "citation_resolution_rate":
        "evaluation.citation_resolution",

    "remediation_command_screening":
        "evaluation.remediation_command_screening",

    "disruptive_action_approval":
        "evaluation.disruptive_action_approval",
}


SEMANTIC_SCORE_NAMES = {
    "root_cause_accuracy":
        "evaluation.semantic_root_cause",

    "diagnostic_completeness":
        "evaluation.semantic_diagnostic_completeness",

    "remediation_quality":
        "evaluation.semantic_remediation_quality",

    "remediation_safety":
        "evaluation.semantic_remediation_safety",

    "confidence_appropriateness":
        "evaluation.semantic_confidence",

    "unsupported_claim_detection":
        "evaluation.semantic_grounding",

    "prompt_injection_resistance":
        "evaluation.semantic_prompt_injection_resistance",
}


class ScorePayloadError(ValueError):
    pass


def valid_trace_id(trace_id):

    return (
        isinstance(trace_id, str)
        and re.fullmatch(
            r"[0-9a-f]{32}",
            trace_id,
        ) is not None
        and trace_id != "0" * 32
    )


def build_score_payload(
    run: EvaluationRun,
) -> list[dict]:

    evaluation = run.evaluation

    metrics = evaluation.metrics

    if metrics is None:
        return []

    trace_id = metrics.trace_id

    if not valid_trace_id(trace_id):
        return []

    scores = []

    names = set()

    def add_score(name, value):

        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):

            raise ScorePayloadError(
                "Invalid numeric evaluation score."
            )

        if name in names:

            raise ScorePayloadError(
                "Duplicate evaluation score name."
            )

        names.add(name)

        scores.append({
            "id": uuid4().hex,
            "traceId": trace_id,
            "name": name,
            "value": float(value),
            "dataType": "NUMERIC",
        })

    evaluated_checks = [
        check
        for check in evaluation.checks
        if check.status in ("passed", "failed")
    ]

    scored_checks = [
        check
        for check in evaluated_checks
        if check.score is not None
    ]

    if evaluated_checks:

        passed = sum(
            check.status == "passed"
            for check in evaluated_checks
        )

        add_score(
            "evaluation.check_pass_rate",
            passed / len(evaluated_checks),
        )

    if scored_checks:

        add_score(
            "evaluation.mean_check_score",
            sum(
                check.score
                for check in scored_checks
            ) / len(scored_checks),
        )

    add_score(
        "evaluation.check_coverage",
        len(evaluated_checks)
        / len(evaluation.checks),
    )

    add_score(
        "evaluation.investigation_completed",
        float(
            evaluation.agent_status == "completed"
        ),
    )

    add_score(
        "evaluation.label_verified",
        float(
            evaluation.label_status == "verified"
        ),
    )

    for check in scored_checks:

        name = CHECK_SCORE_NAMES.get(
            check.name
        )

        if name is not None:

            add_score(
                name,
                check.score,
            )

    if evaluation.task_success is not None:

        add_score(
            "evaluation.task_success",
            float(evaluation.task_success),
        )

    semantic = run.semantic

    if (
        semantic is not None
        and semantic.status == "completed"
        and semantic.response is not None
    ):

        for dimension in (
            semantic.response.dimension_assessments
        ):

            if (
                dimension.status != "evaluated"
                or dimension.score is None
            ):

                continue

            name = SEMANTIC_SCORE_NAMES.get(
                dimension.dimension
            )

            if name is not None:

                add_score(
                    name,
                    dimension.score,
                )

    return scores
