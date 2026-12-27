import unittest

from pydantic import ValidationError

from agents.schemas import (
    EvidenceReference,
    RunbookReference,
    IncidentReport,
)

from agents.schema_adapter import (
    build_gemini_report_schema,
)

class TestRunbookReferences(unittest.TestCase):

    def test_valid_reference(self):

        reference = RunbookReference(
            reference_id="R1",
            purpose="diagnostic_guidance",
            explanation="Guided memory investigation."
        )

        self.assertEqual(
            reference.reference_id,
            "R1"
        )

    def test_invalid_reference_ids(self):

        for reference_id in (
            "E1",
            "R0",
            "R-1",
            "RB-003",
            "R01",
            "",
        ):

            with self.subTest(
                reference_id=reference_id
            ):

                with self.assertRaises(
                    ValidationError
                ):

                    RunbookReference(
                        reference_id=reference_id,
                        purpose="diagnostic_guidance",
                        explanation="Test guidance."
                    )

    def test_evidence_rejects_runbook_id(self):

        with self.assertRaises(ValidationError):

            EvidenceReference(
                evidence_id="R1",
                observation="Invalid evidence."
            )

    def test_valid_purposes(self):

        for purpose in (
            "diagnostic_guidance",
            "remediation_guidance",
            "recovery_guidance",
            "safety_guidance",
        ):

            reference = RunbookReference(
                reference_id="R1",
                purpose=purpose,
                explanation="Test guidance."
            )

            self.assertEqual(
                reference.purpose,
                purpose
            )

    def test_invalid_purpose(self):

        with self.assertRaises(ValidationError):

            RunbookReference(
                reference_id="R1",
                purpose="confirmed_root_cause",
                explanation="Invalid purpose."
            )

    def test_empty_explanation(self):

        with self.assertRaises(ValidationError):

            RunbookReference(
                reference_id="R1",
                purpose="safety_guidance",
                explanation="   "
            )

    def test_explanation_limit(self):

        with self.assertRaises(ValidationError):

            RunbookReference(
                reference_id="R1",
                purpose="safety_guidance",
                explanation="a" * 1001
            )

    def test_unknown_fields_rejected(self):

        with self.assertRaises(ValidationError):

            RunbookReference(
                reference_id="R1",
                purpose="safety_guidance",
                explanation="Test guidance.",
                similarity_score=0.99
            )

    def test_backward_compatible_default(self):

        field = IncidentReport.model_fields[
            "runbook_references"
        ]

        self.assertFalse(
            field.is_required()
        )

        self.assertEqual(
            field.default_factory(),
            []
        )

    def test_gemini_schema_contains_references(self):

        schema = build_gemini_report_schema()

        self.assertIn(
            "runbook_references",
            schema["properties"]
        )

        self.assertIn(
            "RunbookReference",
            schema["$defs"]
        )

    def test_gemini_requires_references(self):

        schema = build_gemini_report_schema()

        self.assertIn(
            "runbook_references",
            schema["required"]
        )

if __name__ == "__main__":

    unittest.main()
