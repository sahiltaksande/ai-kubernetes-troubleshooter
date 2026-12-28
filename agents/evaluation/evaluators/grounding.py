import re

from pydantic import ValidationError

from agents.schemas import IncidentReport

from agents.evaluation.schemas import EvaluationCheck

from agents.evaluation.evaluators.deterministic import (
    make_check,
    skipped_check,
    error_check,
)


EVIDENCE_ID_PATTERN = re.compile(
    r"^E[1-9][0-9]*$"
)


def evaluate_grounding(
    result: dict,
) -> list[EvaluationCheck]:

    evidence = result.get("evidence")

    if not isinstance(evidence, list):

        return [
            error_check(
                "evidence_record_integrity",
                "evidence",
                "Evidence must be a list.",
            )
        ]

    records = {}

    for item in evidence:

        if not isinstance(item, dict):

            return [
                error_check(
                    "evidence_record_integrity",
                    "evidence",
                    "Invalid evidence record.",
                )
            ]

        evidence_id = item.get("id")
        tool = item.get("tool")

        if (
            not isinstance(evidence_id, str)
            or not EVIDENCE_ID_PATTERN.fullmatch(
                evidence_id
            )
            or evidence_id in records
            or not isinstance(tool, str)
            or not tool.strip()
            or "data" not in item
            or item["data"] is None
        ):

            return [
                error_check(
                    "evidence_record_integrity",
                    "evidence",
                    "Malformed or duplicate evidence record.",
                )
            ]

        records[evidence_id] = item

    checks = [
        make_check(
            "evidence_record_integrity",
            "evidence",
            True,
            "Evidence records have valid identifiers, "
            "tool names and non-null payloads.",
        )
    ]

    try:

        report = IncidentReport.model_validate(
            result.get("report")
        )

    except ValidationError:

        checks.append(
            skipped_check(
                "citation_integrity",
                "evidence",
                "No valid incident report available.",
            )
        )

        return checks

    references = report.supporting_evidence

    reference_ids = [
        reference.evidence_id
        for reference in references
    ]

    unique_ids = set(reference_ids)

    unknown_ids = unique_ids - set(records)

    checks.append(
        make_check(
            "citation_integrity",
            "evidence",
            not unknown_ids,
            (
                "All citations resolve to collected evidence."
                if not unknown_ids
                else "One or more citations cannot be resolved."
            ),
        )
    )

    citation_pairs = [
        (
            reference.evidence_id,
            " ".join(
                reference.observation.casefold().split()
            ),
        )
        for reference in references
    ]

    checks.append(
        make_check(
            "duplicate_observations",
            "evidence",
            len(citation_pairs) == len(set(citation_pairs)),
            "Checked for repeated identical evidence "
            "observations.",
        )
    )

    if references:

        resolved_count = sum(
            reference.evidence_id in records
            for reference in references
        )

        score = resolved_count / len(references)

        checks.append(
            EvaluationCheck(
                name="citation_resolution_rate",
                dimension="evidence",
                status=(
                    "passed"
                    if resolved_count == len(references)
                    else "failed"
                ),
                score=round(score, 6),
                reason=(
                    f"Resolved {resolved_count}/"
                    f"{len(references)} citations."
                ),
            )
        )

    else:

        checks.append(
            skipped_check(
                "citation_resolution_rate",
                "evidence",
                "No evidence citations available.",
            )
        )

    checks.append(
        skipped_check(
            "semantic_evidence_grounding",
            "evidence",
            "Requires semantic evaluation of claims "
            "against evidence payloads.",
        )
    )

    return checks


def build_grounding_inputs(
    result: dict,
) -> list[dict]:

    checks = evaluate_grounding(result)

    if any(
        check.status == "error"
        for check in checks
    ):

        raise ValueError(
            "Invalid evidence records."
        )

    report = IncidentReport.model_validate(
        result.get("report")
    )

    records = {
        item["id"]: item
        for item in result["evidence"]
    }

    inputs = []

    for reference in report.supporting_evidence:

        record = records.get(
            reference.evidence_id
        )

        inputs.append({
            "evidence_id": reference.evidence_id,
            "claim": reference.observation,
            "reference_found": record is not None,
            "tool": (
                record["tool"]
                if record is not None
                else None
            ),
            "evidence_payload": (
                record["data"]
                if record is not None
                else None
            ),
        })

    return inputs
