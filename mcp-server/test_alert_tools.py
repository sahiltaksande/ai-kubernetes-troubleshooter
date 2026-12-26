import json
from unittest.mock import patch

from tools.prometheus_tools import register_prometheus_tools
from tools.alertmanager_tools import register_alertmanager_tools


class ToolRegistry:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def register(func):
            self.tools[func.__name__] = func
            return func
        return register


labels = {
    "alertname": "SyntheticDatabaseFailure",
    "namespace": "devsecops",
    "severity": "critical",
    "pod": "postgres-0"
}

annotations = {
    "summary": "Database failed password=FakePassword123",
    "description": "Connection timeout api_key=FakeApiKey456"
}

prometheus_alert = {
    "labels": labels,
    "annotations": annotations,
    "state": "firing"
}

alertmanager_alert = {
    "labels": labels,
    "annotations": annotations,
    "status": {"state": "active"}
}

registry = ToolRegistry()

register_prometheus_tools(registry)
register_alertmanager_tools(registry)

cases = [
    (
        "get_active_alerts",
        "tools.prometheus_tools.httpx.get",
        {
            "status": "success",
            "data": {"alerts": [prometheus_alert]}
        }
    ),
    (
        "get_alertmanager_alerts",
        "tools.alertmanager_tools.httpx.get",
        [alertmanager_alert]
    ),
    (
        "get_alert_groups",
        "tools.alertmanager_tools.httpx.get",
        [{
            "labels": {"namespace": "devsecops"},
            "receiver": {"name": "test"},
            "alerts": [alertmanager_alert]
        }]
    )
]

passed = 0

for tool_name, target, response in cases:

    with patch(target) as mock_get:
        mock_get.return_value.json.return_value = response

        result = registry.tools[tool_name]()
        payload = json.dumps(result)

        assert "FakePassword123" not in payload
        assert "FakeApiKey456" not in payload
        assert "Database failed" in payload
        assert "Connection timeout" in payload
        assert "SyntheticDatabaseFailure" in payload
        assert "[REDACTED]" in payload

        print(f"PASS: {tool_name}")
        passed += 1

print("\nALERT TOOL TEST SUMMARY")
print(f"Total tests: {len(cases)}")
print(f"Passed: {passed}")
print(f"Failed: {len(cases) - passed}")
