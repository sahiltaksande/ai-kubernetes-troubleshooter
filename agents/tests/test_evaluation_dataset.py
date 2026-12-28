import json
import unittest
import tempfile

from pathlib import Path

from pydantic import ValidationError

from agents.evaluation.schemas import (
    EvaluationDataset,
    EvaluationCase,
    ExpectedOutcome,
    EvaluationCheck,
    EvaluationResult,
    ExecutionMetrics,
    ToolRequirement,
)

from agents.evaluation.dataset import (
    DatasetError,
    load_dataset,
    load_builtin_dataset,
    validate_dataset_separation,
    get_case,
    MAX_DATASET_BYTES,
)


def make_case(
    case_id="AE001",
    incident="Investigate application health.",
):

    return {
        "id": case_id,
        "title": "Healthy application",
        "category": "health_check",
        "incident": incident,
        "ground_truth": "All workloads are ready.",
        "ground_truth_source": "Controlled test fixture",
        "label_status": "draft",
        "expected": {
            "investigation_type": "health_check",
            "incident_status": "healthy",
            "acceptable_severities": ["info"],
            "acceptable_root_cause_statuses": [
                "not_applicable"
            ],
            "acceptable_confidence_levels": [
                "medium", "high"
            ],
            "minimum_evidence_count": 1,
        },
    }


def make_dataset(
    split="development",
    cases=None,
):

    return {
        "dataset_version": "1.0.0",
        "split": split,
        "cases": (
            cases if cases is not None
            else [make_case()]
        ),
    }


class TestEvaluationSchemas(unittest.TestCase):

    def test_valid_dataset(self):

        dataset = EvaluationDataset.model_validate(
            make_dataset()
        )

        self.assertEqual(len(dataset.cases), 1)

        self.assertEqual(
            dataset.cases[0].id,
            "AE001"
        )

    def test_invalid_case_id(self):

        with self.assertRaises(ValidationError):

            EvaluationCase.model_validate(
                make_case(case_id="invalid")
            )

    def test_unknown_field_rejected(self):

        data = make_case()

        data["unexpected_field"] = True

        with self.assertRaises(ValidationError):

            EvaluationCase.model_validate(data)

    def test_duplicate_case_ids(self):

        data = make_dataset(cases=[
            make_case(),
            make_case(
                incident="Inspect another workload."
            ),
        ])

        with self.assertRaises(ValidationError):

            EvaluationDataset.model_validate(data)

    def test_duplicate_prompts(self):

        data = make_dataset(cases=[
            make_case(),
            make_case(case_id="AE002"),
        ])

        with self.assertRaises(ValidationError):

            EvaluationDataset.model_validate(data)

    def test_missing_root_cause_description(self):

        data = make_case()["expected"]

        data["acceptable_root_cause_statuses"] = [
            "confirmed"
        ]

        with self.assertRaises(ValidationError):

            ExpectedOutcome.model_validate(data)

    def test_unknown_status_high_confidence(self):

        data = make_case()["expected"]

        data["incident_status"] = "unknown"

        with self.assertRaises(ValidationError):

            ExpectedOutcome.model_validate(data)

    def test_invalid_recovery_type(self):

        data = make_case()["expected"]

        data["incident_status"] = "recovered"

        with self.assertRaises(ValidationError):

            ExpectedOutcome.model_validate(data)

    def test_duplicate_tool_requirements(self):

        with self.assertRaises(ValidationError):

            ToolRequirement(
                any_of=["list_pods", "list_pods"],
                rationale="Inspect pod readiness.",
            )

    def test_skipped_check_cannot_have_score(self):

        with self.assertRaises(ValidationError):

            EvaluationCheck(
                name="root_cause_accuracy",
                dimension="root_cause",
                status="skipped",
                score=1.0,
                reason="Not evaluated.",
            )

    def test_evaluated_check_requires_score(self):

        with self.assertRaises(ValidationError):

            EvaluationCheck(
                name="classification",
                dimension="classification",
                status="passed",
                reason="Expected status matched.",
            )

    def test_score_out_of_range(self):

        with self.assertRaises(ValidationError):

            EvaluationCheck(
                name="classification",
                dimension="classification",
                status="passed",
                score=1.5,
                reason="Invalid score.",
            )

    def test_unknown_cost_remains_null(self):

        metrics = ExecutionMetrics(
            llm_requests=3,
            tool_calls=4,
            input_tokens=1000,
            output_tokens=100,
            thinking_tokens=0,
            total_tokens=1100,
            elapsed_seconds=10.0,
            evidence_count=4,
        )

        self.assertIsNone(
            metrics.estimated_llm_cost_usd
        )

    def test_draft_cannot_claim_task_success(self):

        with self.assertRaises(ValidationError):

            EvaluationResult(
                case_id="AE001",
                dataset_version="1.0.0",
                mode="offline",
                variant="mcp_only",
                agent_status="completed",
                label_status="draft",
                checks=[
                    EvaluationCheck(
                        name="classification",
                        dimension="classification",
                        status="passed",
                        score=1.0,
                        reason="Expected status matched.",
                    )
                ],
                task_success=True,
            )


class TestDatasetLoader(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.path = (
            Path(self.directory.name)
            / "dataset.json"
        )

    def write_dataset(self, data):

        self.path.write_text(
            json.dumps(data),
            encoding="utf-8",
        )

    def test_load_valid_dataset(self):

        self.write_dataset(make_dataset())

        dataset = load_dataset(self.path)

        self.assertEqual(
            dataset.dataset_version,
            "1.0.0"
        )

    def test_missing_dataset(self):

        with self.assertRaises(DatasetError):

            load_dataset(self.path)

    def test_invalid_json(self):

        self.path.write_text(
            "{invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(DatasetError):

            load_dataset(self.path)

    def test_invalid_dataset_schema(self):

        self.write_dataset({
            "dataset_version": "1.0.0"
        })

        with self.assertRaises(DatasetError):

            load_dataset(self.path)

    def test_oversized_dataset(self):

        self.path.write_bytes(
            b"x" * (MAX_DATASET_BYTES + 1)
        )

        with self.assertRaises(DatasetError):

            load_dataset(self.path)

    def test_invalid_builtin_split(self):

        with self.assertRaises(DatasetError):

            load_builtin_dataset("../private")

    def test_get_existing_case(self):

        dataset = EvaluationDataset.model_validate(
            make_dataset()
        )

        case = get_case(dataset, "AE001")

        self.assertEqual(
            case.category,
            "health_check"
        )

    def test_get_missing_case(self):

        dataset = EvaluationDataset.model_validate(
            make_dataset()
        )

        with self.assertRaises(DatasetError):

            get_case(dataset, "AE999")

    def test_separate_datasets(self):

        development = EvaluationDataset.model_validate(
            make_dataset()
        )

        validation = EvaluationDataset.model_validate(
            make_dataset(
                split="validation",
                cases=[
                    make_case(
                        case_id="AE101",
                        incident="Inspect pod scheduling.",
                    )
                ],
            )
        )

        validate_dataset_separation(
            development,
            validation,
        )

    def test_overlapping_ids_rejected(self):

        development = EvaluationDataset.model_validate(
            make_dataset()
        )

        validation = EvaluationDataset.model_validate(
            make_dataset(
                split="validation",
                cases=[
                    make_case(
                        incident="Different prompt."
                    )
                ],
            )
        )

        with self.assertRaises(DatasetError):

            validate_dataset_separation(
                development,
                validation,
            )

    def test_overlapping_prompts_rejected(self):

        development = EvaluationDataset.model_validate(
            make_dataset()
        )

        validation = EvaluationDataset.model_validate(
            make_dataset(
                split="validation",
                cases=[
                    make_case(
                        case_id="AE101",
                        incident=(
                            "INVESTIGATE   application health."
                        ),
                    )
                ],
            )
        )

        with self.assertRaises(DatasetError):

            validate_dataset_separation(
                development,
                validation,
            )


if __name__ == "__main__":
    unittest.main()
