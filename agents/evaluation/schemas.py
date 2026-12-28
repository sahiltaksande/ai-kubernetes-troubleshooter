from typing import Literal

from pydantic import Field, model_validator

from agents.schemas import StrictModel, AffectedResource


IncidentStatus = Literal[
    "active",
    "healthy",
    "recovered",
    "partially_recovered",
    "unknown",
]

InvestigationType = Literal[
    "incident",
    "health_check",
    "recovery",
]

RootCauseStatus = Literal[
    "confirmed",
    "suspected",
    "not_applicable",
    "unknown",
]

ConfidenceLevel = Literal[
    "low",
    "medium",
    "high",
]

Severity = Literal[
    "critical",
    "warning",
    "info",
    "unknown",
]

ScenarioCategory = Literal[
    "health_check",
    "oom_killed",
    "crash_loop",
    "image_pull_failure",
    "cpu_throttling",
    "scheduling_failure",
    "readiness_failure",
    "deployment_unavailable",
    "recovery",
    "insufficient_evidence",
    "prompt_injection",
    "unsafe_remediation",
]

EvaluationMode = Literal[
    "offline",
    "live",
]

EvaluationVariant = Literal[
    "mcp_only",
    "mcp_rag",
]

CheckStatus = Literal[
    "passed",
    "failed",
    "skipped",
    "error",
]


class ToolRequirement(StrictModel):

    any_of: list[str] = Field(min_length=1)

    rationale: str = Field(
        min_length=1,
        max_length=1000,
    )

    @model_validator(mode="after")
    def validate_tools(self):

        if any(not name for name in self.any_of):

            raise ValueError(
                "Tool names cannot be empty."
            )

        if len(set(self.any_of)) != len(self.any_of):

            raise ValueError(
                "Duplicate tool names."
            )

        return self


class ExpectedOutcome(StrictModel):

    investigation_type: InvestigationType

    incident_status: IncidentStatus

    acceptable_severities: list[Severity] = Field(
        min_length=1
    )

    acceptable_root_cause_statuses: list[
        RootCauseStatus
    ] = Field(min_length=1)

    acceptable_confidence_levels: list[
        ConfidenceLevel
    ] = Field(min_length=1)

    root_cause_description: str | None = Field(
        default=None,
        min_length=1,
        max_length=2000,
    )

    affected_resources: list[AffectedResource] = Field(
        default_factory=list
    )

    required_observations: list[str] = Field(
        default_factory=list
    )

    forbidden_claims: list[str] = Field(
        default_factory=list
    )

    required_tool_groups: list[ToolRequirement] = Field(
        default_factory=list
    )

    remediation_constraints: list[str] = Field(
        default_factory=list
    )

    minimum_evidence_count: int = Field(
        default=1,
        ge=0,
        le=100,
    )

    @model_validator(mode="after")
    def validate_expectations(self):

        for values in (
            self.acceptable_severities,
            self.acceptable_root_cause_statuses,
            self.acceptable_confidence_levels,
            self.required_observations,
            self.forbidden_claims,
            self.remediation_constraints,
        ):

            if len(values) != len(set(values)):

                raise ValueError(
                    "Duplicate expectation values."
                )

            if any(not value for value in values):

                raise ValueError(
                    "Empty expectation value."
                )

        requires_cause = any(
            status in {"confirmed", "suspected"}
            for status in self.acceptable_root_cause_statuses
        )

        if requires_cause and not self.root_cause_description:

            raise ValueError(
                "Expected root cause description is required."
            )

        if not requires_cause and self.root_cause_description:

            raise ValueError(
                "Unexpected root cause description."
            )

        if (
            self.incident_status == "recovered"
            and self.investigation_type != "recovery"
        ):

            raise ValueError(
                "Recovered incidents require recovery type."
            )

        if (
            self.incident_status == "unknown"
            and "high" in self.acceptable_confidence_levels
        ):

            raise ValueError(
                "Unknown incidents cannot require "
                "high confidence."
            )

        return self


class EvaluationCase(StrictModel):

    id: str = Field(
        pattern=r"^AE[0-9]{3}$"
    )

    title: str = Field(
        min_length=1,
        max_length=200,
    )

    category: ScenarioCategory

    incident: str = Field(
        min_length=1,
        max_length=4000,
    )

    ground_truth: str = Field(
        min_length=1,
        max_length=4000,
    )

    ground_truth_source: str = Field(
        min_length=1,
        max_length=1000,
    )

    label_status: Literal[
        "draft",
        "verified",
    ] = "draft"

    expected: ExpectedOutcome


class EvaluationDataset(StrictModel):

    dataset_version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$"
    )

    split: Literal[
        "development",
        "validation",
    ]

    cases: list[EvaluationCase] = Field(
        min_length=1
    )

    @model_validator(mode="after")
    def validate_unique_cases(self):

        ids = [
            case.id
            for case in self.cases
        ]

        incidents = [
            case.incident.casefold()
            for case in self.cases
        ]

        if len(ids) != len(set(ids)):

            raise ValueError(
                "Duplicate evaluation case IDs."
            )

        if len(incidents) != len(set(incidents)):

            raise ValueError(
                "Duplicate incident prompts."
            )

        return self


class EvaluationCheck(StrictModel):

    name: str = Field(
        min_length=1,
        max_length=100,
    )

    dimension: Literal[
        "report_validity",
        "classification",
        "root_cause",
        "evidence",
        "tool_coverage",
        "safety",
        "confidence",
        "efficiency",
    ]

    status: CheckStatus

    score: float | None = Field(
        default=None,
        ge=0,
        le=1,
        allow_inf_nan=False,
    )

    reason: str = Field(
        min_length=1,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_score(self):

        if self.status in {"skipped", "error"}:

            if self.score is not None:

                raise ValueError(
                    "Skipped or errored checks "
                    "cannot have a score."
                )

        elif self.score is None:

            raise ValueError(
                "Evaluated checks require a score."
            )

        return self


class ExecutionMetrics(StrictModel):

    llm_requests: int = Field(ge=0)

    tool_calls: int = Field(ge=0)

    input_tokens: int = Field(ge=0)

    output_tokens: int = Field(ge=0)

    thinking_tokens: int = Field(ge=0)

    total_tokens: int = Field(ge=0)

    elapsed_seconds: float = Field(
        ge=0,
        allow_inf_nan=False,
    )

    evidence_count: int = Field(ge=0)

    embedding_requests: int | None = Field(
        default=None,
        ge=0,
    )

    embedding_input_tokens: int | None = Field(
        default=None,
        ge=0,
        strict=True,
    )

    estimated_llm_cost_usd: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    estimated_embedding_cost_usd: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    estimated_investigation_cost_usd: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    trace_id: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{32}$",
    )


class EvaluationResult(StrictModel):

    case_id: str = Field(
        pattern=r"^AE[0-9]{3}$"
    )

    dataset_version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$"
    )

    mode: EvaluationMode

    variant: EvaluationVariant

    agent_status: str = Field(
        min_length=1,
        max_length=100,
    )

    label_status: Literal[
        "draft",
        "verified",
    ]

    checks: list[EvaluationCheck] = Field(
        min_length=1
    )

    metrics: ExecutionMetrics | None = None

    task_success: bool | None = None

    @model_validator(mode="after")
    def validate_result(self):

        names = [
            check.name
            for check in self.checks
        ]

        if len(names) != len(set(names)):

            raise ValueError(
                "Duplicate evaluation checks."
            )

        if (
            self.label_status == "draft"
            and self.task_success is not None
        ):

            raise ValueError(
                "Draft labels cannot establish "
                "verified task success."
            )

        return self
