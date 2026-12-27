from agents.schemas import IncidentReport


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
    "REPORT_VALIDATION_FAILED"
})


class ReportValidationError(ValueError):

    def __init__(self, message, *, codes=()):

        super().__init__(message)

        self.codes = tuple(dict.fromkeys(
            code for code in codes
            if code in VALIDATION_CODES
        )) or ("REPORT_VALIDATION_FAILED",)


def validate_report(
    report: IncidentReport,
    collected_evidence: list[dict]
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

    if errors:
        raise ReportValidationError(
            "Structured report violates validation rules.",
            codes=errors
        )

    return report
