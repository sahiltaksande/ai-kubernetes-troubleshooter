from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)


NonEmptyString = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
    ),
]


class StrictModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True,
        frozen=True,
    )


class RunbookMetadata(StrictModel):

    id: str = Field(
        pattern=r"^RB-[0-9]{3}$"
    )

    title: NonEmptyString

    version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$"
    )

    category: Literal[
        "kubernetes",
        "observability",
        "policy",
    ]

    incident_type: str = Field(
        pattern=r"^[a-z][a-z0-9_]*$"
    )

    severity: Literal[
        "critical",
        "warning",
        "info",
    ]

    tags: list[NonEmptyString] = Field(
        min_length=1
    )

    related_alerts: list[NonEmptyString]

    diagnostic_tools: list[NonEmptyString] = Field(
        min_length=1
    )

    approval_required: Literal[True]

    @field_validator(
        "tags",
        "related_alerts",
        "diagnostic_tools",
    )
    @classmethod
    def validate_unique_values(
        cls,
        values: list[str],
    ) -> list[str]:

        if len(values) != len(set(values)):
            raise ValueError(
                "Duplicate metadata values are not allowed."
            )

        return values


class RunbookDocument(StrictModel):

    metadata: RunbookMetadata

    source: NonEmptyString

    content: NonEmptyString

    content_hash: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )
