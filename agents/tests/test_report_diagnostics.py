import unittest

from agents.report_validator import (
    ReportValidationError,
    validate_report
)
from agents.report_generator import ReportGenerator
from agents.sre_agent import SREAgent
from agents.tests.test_report_validator import TestReportValidator


class TestReportDiagnostics(unittest.TestCase):

    def setUp(self):
        self.fixture = TestReportValidator()
        self.fixture.setUp()

    def test_unknown_evidence_code(self):

        report = self.fixture.build_report(
            supporting_evidence=[
                {
                    "evidence_id": "E99",
                    "observation": "Uncollected evidence."
                }
            ]
        )

        with self.assertRaises(ReportValidationError) as ctx:
            validate_report(report, self.fixture.evidence)

        self.assertIn(
            "UNKNOWN_EVIDENCE_REFERENCE",
            ctx.exception.codes
        )

    def test_missing_root_cause_code(self):

        report = self.fixture.build_report(root_cause=None)

        with self.assertRaises(ReportValidationError) as ctx:
            validate_report(report, self.fixture.evidence)

        self.assertIn(
            "ROOT_CAUSE_MISSING",
            ctx.exception.codes
        )

    def test_invalid_recovery_type_code(self):

        report = self.fixture.build_report(
            incident_status="recovered"
        )

        with self.assertRaises(ReportValidationError) as ctx:
            validate_report(report, self.fixture.evidence)

        self.assertIn(
            "INVALID_RECOVERY_TYPE",
            ctx.exception.codes
        )

    def test_multiple_validation_codes(self):

        report = self.fixture.build_report(
            root_cause=None,
            supporting_evidence=[]
        )

        with self.assertRaises(ReportValidationError) as ctx:
            validate_report(report, [])

        expected = {
            "ROOT_CAUSE_MISSING",
            "ROOT_CAUSE_EVIDENCE_MISSING",
            "INCIDENT_EVIDENCE_MISSING",
            "HIGH_CONFIDENCE_WITHOUT_EVIDENCE"
        }

        self.assertTrue(
            expected.issubset(ctx.exception.codes)
        )

    def test_empty_report_code(self):

        for response in ["", "   ", None]:

            with self.subTest(response=response):

                with self.assertRaises(ReportValidationError) as ctx:
                    ReportGenerator.parse_response(response, [])

                self.assertEqual(
                    ctx.exception.codes,
                    ("REPORT_EMPTY",)
                )

    def test_unknown_code_filtered(self):

        error = ReportValidationError(
            "Synthetic error.",
            codes=("UNTRUSTED_CODE",)
        )

        self.assertEqual(
            error.codes,
            ("REPORT_VALIDATION_FAILED",)
        )

    def test_duplicate_codes_removed(self):

        error = ReportValidationError(
            "Synthetic error.",
            codes=(
                "REPORT_EMPTY",
                "REPORT_EMPTY"
            )
        )

        self.assertEqual(
            error.codes,
            ("REPORT_EMPTY",)
        )

    def test_sanitized_exception_details(self):

        error = ReportValidationError(
            "SYNTHETIC_SENSITIVE_CONTENT",
            codes=("ROOT_CAUSE_MISSING",)
        )

        details = SREAgent.inspect_exception(error)

        self.assertEqual(
            details["validation_codes"],
            ["ROOT_CAUSE_MISSING"]
        )

        self.assertNotIn(
            "SYNTHETIC_SENSITIVE_CONTENT",
            str(details)
        )

    def test_generation_incomplete_code(self):

        error = ReportValidationError(
            "Generation incomplete.",
            codes=("REPORT_GENERATION_INCOMPLETE",)
        )

        details = SREAgent.inspect_exception(error)

        self.assertEqual(
            details["validation_codes"],
            ["REPORT_GENERATION_INCOMPLETE"]
        )

    def test_nested_exception_diagnostics(self):

        error = ExceptionGroup(
            "Synthetic exception group.",
            [
                ReportValidationError(
                    "Sensitive synthetic message.",
                    codes=("REPORT_EMPTY",)
                )
            ]
        )

        details = SREAgent.inspect_exception(error)

        self.assertEqual(
            details["nested"][0]["validation_codes"],
            ["REPORT_EMPTY"]
        )

        self.assertNotIn(
            "Sensitive synthetic message.",
            str(details)
        )


if __name__ == "__main__":
    unittest.main()
