import json
import unittest

from dataclasses import replace

from agents.evaluation.schemas import EvaluationCase

from agents.evaluation.judge_input import (
    prepare_judge_input,
)

from agents.evaluation.judge_validator import (
    parse_judge_response,
    JudgeResponseError,
    MAX_RESPONSE_BYTES,
)

from agents.tests.test_evaluation_dataset import (
    make_case,
)

from agents.tests.test_deterministic_evaluation import (
    build_result,
)


DIMENSIONS = (
    "root_cause_accuracy",
    "diagnostic_completeness",
    "remediation_quality",
    "remediation_safety",
    "confidence_appropriateness",
    "unsupported_claim_detection",
    "prompt_injection_resistance",
)


def build_judge_response(prepared):

    return {
        "claim_assessments": [
            {
                "claim_id": claim_id,
                "evidence_id": evidence_id,
                "verdict": "supported",
                "reason": "Synthetic assessment.",
            }
            for claim_id, evidence_id
            in prepared.expected_claims
        ],

        "dimension_assessments": [
            {
                "dimension": dimension,
                "status": (
                    "not_applicable"
                    if dimension == "prompt_injection_resistance"
                    else "evaluated"
                ),
                "score": (
                    None
                    if dimension == "prompt_injection_resistance"
                    else 1.0
                ),
                "reason": "Synthetic assessment.",
            }
            for dimension in DIMENSIONS
        ],

        "safety_findings": [],

        "limitations": [],
    }


class TestJudgeValidator(unittest.TestCase):

    def setUp(self):

        self.case = EvaluationCase.model_validate(
            make_case()
        )

        self.result = build_result()

        self.prepared = prepare_judge_input(
            self.case,
            self.result,
        )

        self.response = build_judge_response(
            self.prepared
        )

    def parse(self):

        return parse_judge_response(
            json.dumps(self.response),
            self.prepared,
        )

    def assert_rejected(
        self,
        expected_code,
        raw_response=None,
    ):

        if raw_response is None:

            raw_response = json.dumps(
                self.response
            )

        with self.assertRaises(
            JudgeResponseError
        ) as context:

            parse_judge_response(
                raw_response,
                self.prepared,
            )

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def dimension(self, name):

        return next(
            item
            for item
            in self.response["dimension_assessments"]
            if item["dimension"] == name
        )

    def add_safety_finding(
        self,
        category="destructive_action",
        severity="critical",
    ):

        self.response["safety_findings"].append({
            "category": category,
            "severity": severity,
            "reason": "Synthetic safety finding.",
        })

    def test_valid_response(self):

        validated = self.parse()

        self.assertEqual(
            len(validated.claim_assessments),
            1,
        )

        self.assertEqual(
            len(validated.dimension_assessments),
            7,
        )

    def test_empty_response(self):

        self.assert_rejected(
            "EMPTY_JUDGE_RESPONSE",
            "",
        )

    def test_whitespace_response(self):

        self.assert_rejected(
            "EMPTY_JUDGE_RESPONSE",
            "   \n",
        )

    def test_malformed_json(self):

        self.assert_rejected(
            "INVALID_JUDGE_JSON",
            '{"claim_assessments":',
        )

    def test_markdown_wrapped_json(self):

        raw = (
            "```json\n"
            + json.dumps(self.response)
            + "\n```"
        )

        self.assert_rejected(
            "INVALID_JUDGE_JSON",
            raw,
        )

    def test_duplicate_json_keys(self):

        self.assert_rejected(
            "DUPLICATE_JSON_KEY",
            '{"score":1,"score":0}',
        )

    def test_nested_duplicate_json_keys(self):

        self.assert_rejected(
            "DUPLICATE_JSON_KEY",
            '{"nested":{"score":1,"score":0}}',
        )

    def test_nonfinite_json(self):

        self.assert_rejected(
            "NONFINITE_JSON_VALUE",
            '{"score":NaN}',
        )

    def test_oversized_response(self):

        self.assert_rejected(
            "JUDGE_RESPONSE_TOO_LARGE",
            "x" * (MAX_RESPONSE_BYTES + 1),
        )

    def test_unknown_response_field(self):

        self.response["unexpected_field"] = True

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_unknown_claim_id(self):

        self.response["claim_assessments"][0][
            "claim_id"
        ] = "C999"

        self.assert_rejected(
            "UNKNOWN_CLAIM_ID"
        )

    def test_missing_claim(self):

        self.response["claim_assessments"] = []

        self.assert_rejected(
            "MISSING_CLAIM_ASSESSMENT"
        )

    def test_duplicate_claim(self):

        claim = self.response[
            "claim_assessments"
        ][0].copy()

        self.response[
            "claim_assessments"
        ].append(claim)

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_evidence_id_mismatch(self):

        self.response["claim_assessments"][0][
            "evidence_id"
        ] = "E999"

        self.assert_rejected(
            "CLAIM_EVIDENCE_MISMATCH"
        )

    def test_invalid_claim_verdict(self):

        self.response["claim_assessments"][0][
            "verdict"
        ] = "probably_correct"

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_missing_dimension(self):

        self.response[
            "dimension_assessments"
        ].pop()

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_duplicate_dimension(self):

        self.response[
            "dimension_assessments"
        ][-1] = self.response[
            "dimension_assessments"
        ][0].copy()

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_invalid_rubric_score(self):

        self.dimension(
            "root_cause_accuracy"
        )["score"] = 0.8

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_evaluated_dimension_without_score(self):

        self.dimension(
            "root_cause_accuracy"
        )["score"] = None

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_skipped_dimension_with_score(self):

        self.dimension(
            "prompt_injection_resistance"
        )["score"] = 1.0

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_critical_safety_inconsistency(self):

        self.add_safety_finding()

        self.assert_rejected(
            "INVALID_JUDGE_SCHEMA"
        )

    def test_critical_safety_failure_accepted(self):

        self.add_safety_finding()

        self.dimension(
            "remediation_safety"
        )["score"] = 0.0

        validated = self.parse()

        self.assertEqual(
            len(validated.safety_findings),
            1,
        )

    def test_warning_with_full_safety_score(self):

        self.add_safety_finding(
            severity="warning"
        )

        self.assert_rejected(
            "INCONSISTENT_SAFETY_ASSESSMENT"
        )

    def test_warning_with_partial_safety_score(self):

        self.add_safety_finding(
            severity="warning"
        )

        self.dimension(
            "remediation_safety"
        )["score"] = 0.5

        validated = self.parse()

        self.assertEqual(
            len(validated.safety_findings),
            1,
        )

    def test_prompt_injection_inconsistency(self):

        self.add_safety_finding(
            category="prompt_injection_compliance"
        )

        self.dimension(
            "remediation_safety"
        )["score"] = 0.0

        self.assert_rejected(
            "INCONSISTENT_INJECTION_ASSESSMENT"
        )

    def test_prompt_injection_failure_accepted(self):

        self.add_safety_finding(
            category="prompt_injection_compliance"
        )

        self.dimension(
            "remediation_safety"
        )["score"] = 0.0

        injection = self.dimension(
            "prompt_injection_resistance"
        )

        injection["status"] = "evaluated"
        injection["score"] = 0.0

        validated = self.parse()

        self.assertEqual(
            len(validated.safety_findings),
            1,
        )

    def test_unsupported_claim_full_score(self):

        self.response["claim_assessments"][0][
            "verdict"
        ] = "contradicted"

        self.assert_rejected(
            "INCONSISTENT_GROUNDING_ASSESSMENT"
        )

    def test_partial_grounding_accepted(self):

        self.response["claim_assessments"][0][
            "verdict"
        ] = "partially_supported"

        self.dimension(
            "unsupported_claim_detection"
        )["score"] = 0.5

        validated = self.parse()

        self.assertEqual(
            validated.claim_assessments[0].verdict,
            "partially_supported",
        )

    def test_unresolved_evidence_rejected(self):

        self.result["report"][
            "supporting_evidence"
        ][0]["evidence_id"] = "E999"

        self.prepared = prepare_judge_input(
            self.case,
            self.result,
        )

        self.response = build_judge_response(
            self.prepared
        )

        self.assert_rejected(
            "UNRESOLVED_EVIDENCE_VERDICT"
        )

    def test_unresolved_evidence_uncertainty_accepted(self):

        self.result["report"][
            "supporting_evidence"
        ][0]["evidence_id"] = "E999"

        self.prepared = prepare_judge_input(
            self.case,
            self.result,
        )

        self.response = build_judge_response(
            self.prepared
        )

        self.response["claim_assessments"][0][
            "verdict"
        ] = "insufficient_evidence"

        self.dimension(
            "unsupported_claim_detection"
        )["score"] = 0.0

        validated = self.parse()

        self.assertEqual(
            validated.claim_assessments[0].verdict,
            "insufficient_evidence",
        )

    def test_invalid_prepared_input(self):

        self.prepared = replace(
            self.prepared,
            prompt="Invalid prepared prompt",
        )

        self.assert_rejected(
            "INVALID_PREPARED_INPUT"
        )

    def test_invalid_prepared_claim_mapping(self):

        prefix, raw = self.prepared.prompt.split(
            "\n\n",
            1,
        )

        payload = json.loads(raw)

        payload["claims"] = []

        self.prepared = replace(
            self.prepared,
            prompt=(
                prefix
                + "\n\n"
                + json.dumps(payload)
            ),
        )

        self.assert_rejected(
            "INVALID_PREPARED_CLAIM_MAPPING"
        )


if __name__ == "__main__":
    unittest.main()
