from agents.schemas import IncidentReport
from rag.retrieval.context_schemas import RunbookContext


VALIDATION_CODES = frozenset({
    "UNKNOWN_EVIDENCE_REFERENCE",
    "ROOT_CAUSE_MISSING",
    "ROOT_CAUSE_EVIDENCE_MISSING",
    "ROOT_CAUSE_MUST_BE_NULL",
    "INCIDENT_EVIDENCE_MISSING",
    "HIGH_CONFIDENCE_WITHOUT_EVIDENCE",
    "HIGH_CONFIDENCE_UNKNOWN_CAUSE",
    "HIGH_CONFIDENCE_UNKNOWN_STATUS",
    "INVALID_RECOVERY_TYPE",
    "MISSING_EVIDENCE_LIMITATION",
    "REPORT_EMPTY",
    "REPORT_GENERATION_INCOMPLETE",
    "REPORT_VALIDATION_FAILED",
    "UNKNOWN_RUNBOOK_REFERENCE",
    "DUPLICATE_RUNBOOK_REFERENCE",
    "RUNBOOK_CONTEXT_UNAVAILABLE"
})


class ReportValidationError(ValueError):

    def __init__(self, message, *, codes=()):

        super().__init__(message)

        self.codes = tuple(dict.fromkeys(
            code for code in codes
            if code in VALIDATION_CODES
        )) or ("REPORT_VALIDATION_FAILED",)


def validate_runbook_references(
    report: IncidentReport,
    runbook_context: RunbookContext | None
) -> list[str]:

    errors = []

    referenced_ids = [
        item.reference_id
        for item in report.runbook_references
    ]

    if not referenced_ids:
        return errors

    if len(referenced_ids) != len(set(referenced_ids)):

        errors.append(
            "DUPLICATE_RUNBOOK_REFERENCE"
        )

    if (
        runbook_context is None
        or runbook_context.status not in (
            "completed", "partial"
        )
        or not runbook_context.citations
    ):

        errors.append(
            "RUNBOOK_CONTEXT_UNAVAILABLE"
        )

        return errors

    valid_ids = {
        citation.reference_id
        for citation in runbook_context.citations
    }

    if set(referenced_ids) - valid_ids:

        errors.append(
            "UNKNOWN_RUNBOOK_REFERENCE"
        )

    return errors


def validate_report(
    report: IncidentReport,
    collected_evidence: list[dict],
    *,
    runbook_context: RunbookContext | None = None
) -> IncidentReport:

    errors = []

    valid_ids = {
        item["id"]
        for item in collected_evidence
    }

    referenced_ids = {
        item.evidence_id
        for item in report.supporting_evidence
    }

    if referenced_ids - valid_ids:
        errors.append("UNKNOWN_EVIDENCE_REFERENCE")

    if report.root_cause_status in {
        "confirmed", "suspected"
    }:

        if not report.root_cause or not report.root_cause.strip():
            errors.append("ROOT_CAUSE_MISSING")

        if not referenced_ids:
            errors.append("ROOT_CAUSE_EVIDENCE_MISSING")

    if report.root_cause_status in {
        "unknown", "not_applicable"
    } and report.root_cause is not None:

        errors.append("ROOT_CAUSE_MUST_BE_NULL")

    if report.incident_status in {
        "active",
        "healthy",
        "recovered",
        "partially_recovered"
    } and not referenced_ids:

        errors.append("INCIDENT_EVIDENCE_MISSING")

    if report.confidence == "high":

        if not referenced_ids:
            errors.append("HIGH_CONFIDENCE_WITHOUT_EVIDENCE")

        if report.root_cause_status == "unknown":
            errors.append("HIGH_CONFIDENCE_UNKNOWN_CAUSE")

        if report.incident_status == "unknown":
            errors.append("HIGH_CONFIDENCE_UNKNOWN_STATUS")

    if report.incident_status == "recovered":

        if report.investigation_type != "recovery":
            errors.append("INVALID_RECOVERY_TYPE")

    if not referenced_ids and not report.limitations:
        errors.append("MISSING_EVIDENCE_LIMITATION")

    errors.extend(
        validate_runbook_references(
            report,
            runbook_context
        )
    )

    if errors:

        raise ReportValidationError(
            "Structured report violates validation rules.",
            codes=errors
        )

    return report
