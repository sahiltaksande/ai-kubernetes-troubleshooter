from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class StrictModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


class AffectedResource(StrictModel):

    kind: str = Field(min_length=1)
    name: str = Field(min_length=1)
    namespace: str = Field(min_length=1)


class EvidenceReference(StrictModel):

    evidence_id: str = Field(
        pattern=r"^E[1-9][0-9]*$"
    )

    observation: str = Field(min_length=1)


class RunbookReference(StrictModel):

    reference_id: str = Field(
        pattern=r"^R[1-9][0-9]*$"
    )

    purpose: Literal[
        "diagnostic_guidance",
        "remediation_guidance",
        "recovery_guidance",
        "safety_guidance"
    ]

    explanation: str = Field(
        min_length=1,
        max_length=1000
    )


class RemediationStep(StrictModel):

    action: str = Field(min_length=1)
    rationale: str = Field(min_length=1)


class IncidentReport(StrictModel):

    investigation_type: Literal[
        "incident",
        "health_check",
        "recovery"
    ]

    incident_status: Literal[
        "active",
        "healthy",
        "recovered",
        "partially_recovered",
        "unknown"
    ]

    severity: Literal[
        "critical",
        "warning",
        "info",
        "unknown"
    ]

    summary: str = Field(min_length=1)

    affected_resources: list[AffectedResource]

    observed_symptoms: list[str]

    root_cause: str | None

    root_cause_status: Literal[
        "confirmed",
        "suspected",
        "not_applicable",
        "unknown"
    ]

    confidence: Literal[
        "low",
        "medium",
        "high"
    ]

    supporting_evidence: list[EvidenceReference]

    runbook_references: list[RunbookReference] = Field(
        default_factory=list
    )

    recommended_remediation: list[RemediationStep]

    recovery_verification_steps: list[str]

    limitations: list[str]
