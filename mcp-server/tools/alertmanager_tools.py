from security.error_handler import safe_tool
import os

import httpx
from security.redaction import redact_text, redact_data


ALERTMANAGER_URL = os.getenv(
    "ALERTMANAGER_URL",
    "http://localhost:9093"
).rstrip("/")

NAMESPACE = "devsecops"
TIMEOUT = 15
MAX_ALERTS = 100


# --------------------------------------------------
# Alertmanager API Helper
# --------------------------------------------------

def query_alertmanager(endpoint: str) -> list[dict]:

    response = httpx.get(
        f"{ALERTMANAGER_URL}/api/v2/{endpoint}",
        params={
            "filter": f'namespace="{NAMESPACE}"'
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, list):
        raise RuntimeError(
            "Unexpected Alertmanager response"
        )

    return payload


# --------------------------------------------------
# Normalize Alert Information
# --------------------------------------------------

def format_alert(alert: dict) -> dict:

    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    status = alert.get("status", {})

    return {
        "fingerprint": alert.get("fingerprint"),
        "alert_name": labels.get("alertname"),
        "severity": labels.get("severity"),
        "namespace": labels.get("namespace"),
        "pod": labels.get("pod"),
        "container": labels.get("container"),
        "deployment": labels.get("deployment"),
        "state": status.get("state"),
        "starts_at": alert.get("startsAt"),
        "ends_at": alert.get("endsAt"),
        "silenced_by": status.get("silencedBy", []),
        "inhibited_by": status.get("inhibitedBy", []),
        "muted_by": status.get("mutedBy", []),
        "receivers": [
            receiver.get("name")
            for receiver in alert.get("receivers", [])
        ],
        "summary": redact_text(annotations.get("summary", ""))[:500],
        "description": redact_text(annotations.get(
            "description", ""
        ))[:2000],
        "runbook_url": annotations.get("runbook_url")
    }


# --------------------------------------------------
# Register Alertmanager MCP Tools
# --------------------------------------------------

def register_alertmanager_tools(mcp):

    @mcp.tool()
    @safe_tool
    def get_alertmanager_alerts() -> list[dict]:
        """Retrieve application alerts and suppression status."""

        alerts = query_alertmanager("alerts")

        results = [
            format_alert(alert)
            for alert in alerts
            if alert.get("labels", {}).get(
                "namespace"
            ) == NAMESPACE
        ]

        return redact_data(results[:MAX_ALERTS])


    @mcp.tool()
    @safe_tool
    def get_alert_groups() -> list[dict]:
        """Retrieve grouped application alerts for incident correlation."""

        groups = query_alertmanager("alerts/groups")

        results = []
        remaining = MAX_ALERTS

        for group in groups:

            alerts = [
                format_alert(alert)
                for alert in group.get("alerts", [])
                if alert.get("labels", {}).get(
                    "namespace"
                ) == NAMESPACE
            ]

            if not alerts:
                continue

            if remaining <= 0:
                break

            selected = alerts[:remaining]

            results.append({
                "group_labels": group.get("labels", {}),
                "receiver": group.get(
                    "receiver", {}
                ).get("name"),
                "alert_count": len(alerts),
                "returned_alert_count": len(selected),
                "alerts": selected
            })

            remaining -= len(selected)

        return redact_data(results)
