from typing import Literal

from pydantic import Field, model_validator

from rag.schemas import StrictModel, NonEmptyString


class EvaluationCase(StrictModel):

    id: str = Field(pattern=r"^Q[0-9]{3}$")

    query: NonEmptyString = Field(max_length=4000)

    expected_runbooks: list[str]

    expected_sections: list[str]

    category: Literal[
        "single_incident",
        "multi_incident",
        "recovery",
        "policy",
        "alert_correlation",
        "out_of_domain",
    ]

    @model_validator(mode="after")
    def validate_expectations(self):

        if len(set(self.expected_runbooks)) != len(
            self.expected_runbooks
        ):
            raise ValueError("Duplicate expected runbooks.")

        if len(set(self.expected_sections)) != len(
            self.expected_sections
        ):
            raise ValueError("Duplicate expected sections.")

        if self.category == "out_of_domain":

            if self.expected_runbooks or self.expected_sections:

                raise ValueError(
                    "Out-of-domain cases cannot have "
                    "expected runbooks or sections."
                )

        elif not self.expected_runbooks or not self.expected_sections:

            raise ValueError(
                "In-domain cases require relevance labels."
            )

        return self


class EvaluationDataset(StrictModel):

    dataset_version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$",
    )

    cases: list[EvaluationCase] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_cases(self):

        ids = [case.id for case in self.cases]

        queries = [
            case.query.casefold()
            for case in self.cases
        ]

        if len(set(ids)) != len(ids):

            raise ValueError("Duplicate evaluation case IDs.")

        if len(set(queries)) != len(queries):

            raise ValueError("Duplicate evaluation queries.")

        return self
