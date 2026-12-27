from agents.schemas import IncidentReport


class ReportValidationError(ValueError):
    pass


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

    unknown_ids = referenced_ids - valid_ids

    if unknown_ids:
        errors.append(
            "Unknown evidence references: "
            + ", ".join(sorted(unknown_ids))
        )

    if report.root_cause_status in {
        "confirmed", "suspected"
    }:
        if not report.root_cause or not report.root_cause.strip():
            errors.append("Root cause description is missing.")

        if not referenced_ids:
            errors.append("Root cause requires supporting evidence.")

    if report.root_cause_status in {
        "unknown", "not_applicable"
    } and report.root_cause is not None:
        errors.append("Root cause must be null for this diagnosis status.")

    if report.incident_status in {
        "active",
        "healthy",
        "recovered",
        "partially_recovered"
    } and not referenced_ids:
        errors.append("Incident status requires supporting evidence.")

    if report.confidence == "high":

        if not referenced_ids:
            errors.append("High confidence requires evidence.")

        if report.root_cause_status == "unknown":
            errors.append("Unknown root cause cannot have high confidence.")

        if report.incident_status == "unknown":
            errors.append("Unknown incident status cannot have high confidence.")

    if report.incident_status == "recovered":
        if report.investigation_type != "recovery":
            errors.append("Recovered status requires a recovery investigation.")

    if not referenced_ids and not report.limitations:
        errors.append("Missing evidence must be disclosed in limitations.")

    if errors:
        raise ReportValidationError("; ".join(errors))

    return report
