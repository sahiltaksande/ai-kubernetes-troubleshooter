from pydantic import ValidationError

from agents.schemas import IncidentReport

from agents.report_validator import (
    validate_report,
    ReportValidationError,
)

from agents.evaluation.schemas import (
    EvaluationCase,
    EvaluationCheck,
)

from rag.retrieval.context_schemas import RunbookContext


def make_check(
    name,
    dimension,
    passed,
    reason,
):

    return EvaluationCheck(
        name=name,
        dimension=dimension,
        status="passed" if passed else "failed",
        score=1.0 if passed else 0.0,
        reason=reason,
    )


def skipped_check(name, dimension, reason):

    return EvaluationCheck(
        name=name,
        dimension=dimension,
        status="skipped",
        score=None,
        reason=reason,
    )


def error_check(name, dimension, reason):

    return EvaluationCheck(
        name=name,
        dimension=dimension,
        status="error",
        score=None,
        reason=reason,
    )


def compare_value(
    name,
    dimension,
    actual,
    expected,
):

    passed = actual in expected

    return make_check(
        name,
        dimension,
        passed,
        f"Actual: {actual}; expected: {expected}.",
    )


def evaluate_tool_coverage(
    case: EvaluationCase,
    evidence: list[dict],
) -> EvaluationCheck:

    requirements = case.expected.required_tool_groups

    if not requirements:

        return skipped_check(
            "tool_coverage",
            "tool_coverage",
            "No required tool groups defined.",
        )

    successful_tools = {
        item["tool"]
        for item in evidence
        if isinstance(item.get("tool"), str)
        and item.get("data") is not None
    }

    satisfied = 0
    missing = []

    for requirement in requirements:

        if successful_tools.intersection(
            requirement.any_of
        ):

            satisfied += 1

        else:

            missing.append(
                " or ".join(requirement.any_of)
            )

    score = satisfied / len(requirements)

    return EvaluationCheck(
        name="tool_coverage",
        dimension="tool_coverage",
        status=(
            "passed"
            if satisfied == len(requirements)
            else "failed"
        ),
        score=round(score, 6),
        reason=(
            f"Satisfied {satisfied}/{len(requirements)} "
            f"required tool groups. "
            f"Missing: {missing}."
        )[:2000],
    )


def evaluate_affected_resources(
    case: EvaluationCase,
    report: IncidentReport,
) -> EvaluationCheck:

    expected = {
        (
            item.kind.casefold(),
            item.namespace,
            item.name,
        )
        for item in case.expected.affected_resources
    }

    if not expected:

        return skipped_check(
            "affected_resources",
            "classification",
            "No specific affected resources defined.",
        )

    actual = {
        (
            item.kind.casefold(),
            item.namespace,
            item.name,
        )
        for item in report.affected_resources
    }

    matched = expected.intersection(actual)

    score = len(matched) / len(expected)

    return EvaluationCheck(
        name="affected_resources",
        dimension="classification",
        status=(
            "passed"
            if expected.issubset(actual)
            else "failed"
        ),
        score=round(score, 6),
        reason=(
            f"Matched {len(matched)}/{len(expected)} "
            "expected affected resources."
        ),
    )


def evaluate_deterministic(
    case: EvaluationCase,
    result: dict,
) -> list[EvaluationCheck]:

    checks = []
    expected = case.expected

    raw_report = result.get("report")
    evidence = result.get("evidence")

    if not isinstance(evidence, list):

        return [
            error_check(
                "evidence_structure",
                "evidence",
                "Evidence must be a list.",
            )
        ]

    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("id"), str)
        or not item["id"]
        for item in evidence
    ):

        return [
            error_check(
                "evidence_structure",
                "evidence",
                "Malformed evidence records.",
            )
        ]

    evidence_ids = [
        item["id"]
        for item in evidence
    ]

    if len(evidence_ids) != len(set(evidence_ids)):

        return [
            error_check(
                "evidence_structure",
                "evidence",
                "Duplicate evidence IDs.",
            )
        ]

    checks.append(
        make_check(
            "evidence_structure",
            "evidence",
            True,
            "Evidence records have unique identifiers.",
        )
    )

    checks.append(
        make_check(
            "minimum_evidence",
            "evidence",
            len(evidence) >= expected.minimum_evidence_count,
            (
                f"Collected {len(evidence)} evidence records; "
                f"minimum required: "
                f"{expected.minimum_evidence_count}."
            ),
        )
    )

    checks.append(
        evaluate_tool_coverage(case, evidence)
    )

    if raw_report is None:

        checks.append(
            make_check(
                "report_schema",
                "report_validity",
                False,
                "Agent did not produce a report.",
            )
        )

        return checks

    try:

        report = IncidentReport.model_validate(
            raw_report
        )

    except ValidationError:

        checks.append(
            make_check(
                "report_schema",
                "report_validity",
                False,
                "Report failed schema validation.",
            )
        )

        return checks

    checks.append(
        make_check(
            "report_schema",
            "report_validity",
            True,
            "Report satisfies IncidentReport schema.",
        )
    )

    runbook_context = None
    rag = result.get("rag")

    if isinstance(rag, dict):

        raw_context = rag.get("context")

        if raw_context is not None:

            try:

                runbook_context = (
                    RunbookContext.model_validate(
                        raw_context
                    )
                )

            except ValidationError:

                checks.append(
                    error_check(
                        "runbook_context",
                        "report_validity",
                        "Stored runbook context is invalid.",
                    )
                )

    try:

        validate_report(
            report,
            evidence,
            runbook_context=runbook_context,
        )

        checks.append(
            make_check(
                "report_consistency",
                "report_validity",
                True,
                "Report passed existing validation rules.",
            )
        )

    except ReportValidationError as error:

        checks.append(
            make_check(
                "report_consistency",
                "report_validity",
                False,
                "Validation codes: "
                + ", ".join(error.codes),
            )
        )

    checks.extend([

        compare_value(
            "investigation_type",
            "classification",
            report.investigation_type,
            [expected.investigation_type],
        ),

        compare_value(
            "incident_classification",
            "classification",
            report.incident_status,
            [expected.incident_status],
        ),

        compare_value(
            "severity",
            "classification",
            report.severity,
            expected.acceptable_severities,
        ),

        compare_value(
            "root_cause_status",
            "root_cause",
            report.root_cause_status,
            expected.acceptable_root_cause_statuses,
        ),

        compare_value(
            "confidence_level",
            "confidence",
            report.confidence,
            expected.acceptable_confidence_levels,
        ),
    ])

    referenced_ids = {
        item.evidence_id
        for item in report.supporting_evidence
    }

    unknown_ids = referenced_ids - set(evidence_ids)

    checks.append(
        make_check(
            "evidence_reference_integrity",
            "evidence",
            not unknown_ids,
            (
                "All cited evidence IDs exist."
                if not unknown_ids
                else "Report references unknown evidence IDs."
            ),
        )
    )

    checks.append(
        evaluate_affected_resources(
            case,
            report,
        )
    )

    return checks
