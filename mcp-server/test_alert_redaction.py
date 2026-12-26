import json
from unittest.mock import patch

from tools.alertmanager_tools import format_alert
from security.redaction import redact_data


alert = {
    "fingerprint": "synthetic-test",
    "labels": {
        "alertname": "SyntheticDatabaseFailure",
        "namespace": "devsecops",
        "severity": "critical",
        "pod": "postgres-0"
    },
    "annotations": {
        "summary": "Database failed password=FakePassword123",
        "description": (
            "Connection timeout. api_key=FakeApiKey456 "
            "Bearer FakeToken789"
        ),
        "runbook_url": (
            "https://user:FakeURLPassword@example.com/runbook"
        )
    },
    "status": {
        "state": "active"
    }
}

result = redact_data(format_alert(alert))
payload = json.dumps(result)

secrets = [
    "FakePassword123",
    "FakeApiKey456",
    "FakeToken789",
    "FakeURLPassword"
]

evidence = [
    "Database failed",
    "Connection timeout",
    "SyntheticDatabaseFailure",
    "postgres-0",
    "critical"
]

passed = 0
failed = 0

for index, secret in enumerate(secrets, 1):
    if secret not in payload:
        print(f"PASS: Sensitive value {index} redacted")
        passed += 1
    else:
        print(f"FAIL: Sensitive value {index} exposed")
        failed += 1

for value in evidence:
    if value in payload:
        print(f"PASS: Evidence preserved: {value}")
        passed += 1
    else:
        print(f"FAIL: Evidence missing: {value}")
        failed += 1

print("\nALERT REDACTION TEST SUMMARY")
print(f"Total tests: {passed + failed}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

raise SystemExit(1 if failed else 0)
