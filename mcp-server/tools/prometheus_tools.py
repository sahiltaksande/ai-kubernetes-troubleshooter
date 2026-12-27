from security.error_handler import safe_tool
import os
import httpx
import math
from security.redaction import redact_data


PROMETHEUS_URL = os.getenv(
    "PROMETHEUS_URL",
    "http://localhost:9090"
).rstrip("/")

NAMESPACE = "devsecops"
TIMEOUT = 15


# --------------------------------------------------
# Prometheus API Helper
# --------------------------------------------------

def query_prometheus(query: str) -> list[dict]:

    response = httpx.get(
        f"{PROMETHEUS_URL}/api/v1/query",
        params={
            "query": query,
            "timeout": "10s"
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    payload = response.json()

    if payload.get("status") != "success":
        raise RuntimeError(
            "Prometheus query failed"
        )

    return payload["data"]["result"]


# --------------------------------------------------
# Register Prometheus MCP Tools
# --------------------------------------------------

def register_prometheus_tools(mcp):

    @mcp.tool()
    @safe_tool
    def get_pod_cpu_usage() -> list[dict]:
        """Get average pod CPU usage in millicores over five minutes."""

        query = (
            'sum by (pod) ('
            'rate(container_cpu_usage_seconds_total'
            '{namespace="devsecops",container!="",'
            'container!="POD"}[5m])) * 1000'
        )

        results = query_prometheus(query)

        return redact_data([
            {
                "pod": item["metric"]["pod"],
                "cpu_millicores": round(
                    float(item["value"][1]), 2
                )
            }
            for item in results
        ])


    @mcp.tool()
    @safe_tool
    def get_container_cpu_throttling() -> list[dict]:
        """Get percentage of CPU scheduling periods throttled per container
        over five minutes. Missing metrics do not indicate zero throttling.
        This metric does not measure application latency or lost CPU time.
        """

        query = (
            '100 * sum by (pod, container) ('
            'rate(container_cpu_cfs_throttled_periods_total'
            '{namespace="devsecops",container!="",'
            'container!="POD"}[5m])) / '
            '(sum by (pod, container) ('
            'rate(container_cpu_cfs_periods_total'
            '{namespace="devsecops",container!="",'
            'container!="POD"}[5m])) > 0)'
        )

        results = query_prometheus(query)
        diagnostics = []

        for item in results:
            value = float(item["value"][1])

            if not math.isfinite(value):
                continue

            if not 0 <= value <= 100:
                continue

            diagnostics.append({
                "pod": item["metric"]["pod"],
                "container": item["metric"]["container"],
                "cpu_throttled_periods_percent": round(value, 2),
                "window_minutes": 5
            })

        return redact_data(diagnostics)


    @mcp.tool()
    @safe_tool
    def get_pod_memory_usage() -> list[dict]:
        """Get current pod memory working set in MiB."""

        query = (
            'sum by (pod) ('
            'container_memory_working_set_bytes'
            '{namespace="devsecops",container!="",'
            'container!="POD"}) / 1024 / 1024'
        )

        results = query_prometheus(query)

        return redact_data([
            {
                "pod": item["metric"]["pod"],
                "memory_mib": round(
                    float(item["value"][1]), 2
                )
            }
            for item in results
        ])


    @mcp.tool()
    @safe_tool
    def get_container_restarts() -> list[dict]:
        """Get estimated container restart increases over 15 minutes."""

        query = (
            'increase(kube_pod_container_status_restarts_total'
            '{namespace="devsecops"}[15m])'
        )

        results = query_prometheus(query)

        return redact_data([
            {
                "pod": item["metric"]["pod"],
                "container": item["metric"]["container"],
                "restarts_last_15m": round(
                    float(item["value"][1]), 2
                )
            }
            for item in results
        ])


    @mcp.tool()
    @safe_tool
    def get_active_alerts() -> list[dict]:
        """Retrieve firing Prometheus alerts for the application namespace."""

        response = httpx.get(
            f"{PROMETHEUS_URL}/api/v1/alerts",
            timeout=TIMEOUT
        )

        response.raise_for_status()

        payload = response.json()

        if payload.get("status") != "success":
            raise RuntimeError("Failed to retrieve alerts")

        alerts = payload["data"]["alerts"]

        return redact_data([
            {
                "alert_name": alert["labels"].get("alertname"),
                "severity": alert["labels"].get("severity"),
                "namespace": alert["labels"].get("namespace"),
                "pod": alert["labels"].get("pod"),
                "deployment": alert["labels"].get("deployment"),
                "state": alert["state"],
                "active_since": alert.get("activeAt"),
                "summary": alert["annotations"].get("summary"),
                "description": alert["annotations"].get("description")
            }
            for alert in alerts
            if alert["state"] == "firing"
            and alert["labels"].get("namespace") == NAMESPACE
        ])
