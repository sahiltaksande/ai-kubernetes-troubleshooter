import json
import unittest

from copy import deepcopy

from agents.evidence_optimizer import compact_json
from agents.report_generator import ReportGenerator


class TestContextSerialization(unittest.TestCase):

    def setUp(self):

        self.incident = "Investigate application health."

        self.evidence = [
            {
                "id": "E1",
                "tool": "get_pod_details",
                "data": {
                    "name": "postgres-0",
                    "namespace": "devsecops",
                    "ready": False,
                    "restart_count": 3,
                    "message": None,
                    "last_termination": {
                        "reason": "OOMKilled",
                        "exit_code": 137,
                    },
                },
            }
        ]

    def test_compact_json_roundtrip(self):

        payload = {
            "incident_description": self.incident,
            "diagnostic_evidence": self.evidence,
        }

        self.assertEqual(
            json.loads(compact_json(payload)),
            payload,
        )

    def test_compact_json_smaller(self):

        original = json.dumps(
            self.evidence,
            ensure_ascii=False,
        )

        optimized = compact_json(self.evidence)

        self.assertLess(
            len(optimized.encode("utf-8")),
            len(original.encode("utf-8")),
        )

    def test_unicode_preserved(self):

        payload = {
            "message": "कुबेरनेटिस तपासणी"
        }

        optimized = compact_json(payload)

        self.assertEqual(
            json.loads(optimized),
            payload,
        )

        self.assertIn(
            payload["message"],
            optimized,
        )

    def test_log_whitespace_preserved(self):

        payload = {
            "logs": "ERROR:  failure\n  details\tvalue"
        }

        self.assertEqual(
            json.loads(compact_json(payload)),
            payload,
        )

    def test_report_prompt_preserves_evidence(self):

        prompt = ReportGenerator.build_prompt(
            self.incident,
            self.evidence,
        )

        payload = json.loads(prompt)

        self.assertEqual(
            payload["diagnostic_evidence"],
            self.evidence,
        )

    def test_report_prompt_preserves_incident(self):

        prompt = ReportGenerator.build_prompt(
            self.incident,
            self.evidence,
        )

        self.assertEqual(
            json.loads(prompt)["incident_description"],
            self.incident,
        )

    def test_report_prompt_preserves_notes(self):

        notes = "Historical OOM event.\nCurrent state unknown."

        prompt = ReportGenerator.build_prompt(
            self.incident,
            self.evidence,
            notes,
        )

        self.assertEqual(
            json.loads(prompt)["investigation_notes"],
            notes,
        )

    def test_report_prompt_is_compact(self):

        prompt = ReportGenerator.build_prompt(
            self.incident,
            self.evidence,
        )

        self.assertEqual(
            prompt,
            compact_json(json.loads(prompt)),
        )

    def test_original_evidence_unchanged(self):

        original = deepcopy(self.evidence)

        ReportGenerator.build_prompt(
            self.incident,
            self.evidence,
        )

        self.assertEqual(
            self.evidence,
            original,
        )

    def test_empty_evidence_preserved(self):

        prompt = ReportGenerator.build_prompt(
            self.incident,
            [],
        )

        self.assertEqual(
            json.loads(prompt)["diagnostic_evidence"],
            [],
        )


if __name__ == "__main__":

    unittest.main()
