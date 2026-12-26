from security.error_handler import safe_tool
import os
import json
import time
from datetime import datetime, timezone

import httpx
from security.redaction import redact_text


LOKI_URL = os.getenv(
    "LOKI_URL",
    "http://localhost:3100"
).rstrip("/")

NAMESPACE = "devsecops"
TIMEOUT = 15

ALLOWED_SERVICES = {
    "frontend",
    "user-service",
    "product-service",
    "order-service",
    "postgres"
}


# --------------------------------------------------
# Loki API Helper
# --------------------------------------------------

def query_loki(
    query: str,
    minutes: int = 30,
    limit: int = 50
) -> list[dict]:

    # Restrict query range and response size
    minutes = max(1, min(minutes, 120))
    limit = max(1, min(limit, 100))

    end = time.time_ns()
    start = end - minutes * 60 * 1_000_000_000

    response = httpx.get(
        f"{LOKI_URL}/loki/api/v1/query_range",
        params={
            "query": query,
            "start": str(start),
            "end": str(end),
            "limit": limit,
            "direction": "backward"
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    payload = response.json()

    if payload.get("status") != "success":
        raise RuntimeError("Loki query failed")

    entries = []

    for stream in payload["data"]["result"]:

        labels = stream["stream"]

        for value in stream["values"]:

            timestamp_ns = int(value[0])

            timestamp = datetime.fromtimestamp(
                timestamp_ns / 1_000_000_000,
                tz=timezone.utc
            ).isoformat()

            entries.append({
                "timestamp_ns": timestamp_ns,
                "timestamp": timestamp,
                "namespace": labels.get("namespace"),
                "pod": labels.get("pod"),
                "container": labels.get("container"),
                "service": labels.get("app"),
                "level": labels.get("detected_level"),
                "message": redact_text(value[1].strip())[:2000]
            })

    entries.sort(
        key=lambda entry: entry["timestamp_ns"],
        reverse=True
    )

    # Bound total serialized log data
    results = []
    total_bytes = 0

    for entry in entries[:limit]:

        entry.pop("timestamp_ns")

        size = len(
            json.dumps(entry).encode("utf-8")
        ) + 2

        if total_bytes + size > 16384:
            break

        results.append(entry)
        total_bytes += size

    return results


# --------------------------------------------------
# Register Loki MCP Tools
# --------------------------------------------------

def register_loki_tools(mcp):

    @mcp.tool()
    @safe_tool
    def get_recent_logs(
        minutes: int = 15,
        limit: int = 30
    ) -> list[dict]:
        """Retrieve recent application logs across workloads."""

        query = '{namespace="devsecops"}'

        return query_loki(
            query=query,
            minutes=minutes,
            limit=limit
        )


    @mcp.tool()
    @safe_tool
    def get_error_logs(
        minutes: int = 60,
        limit: int = 50
    ) -> list[dict]:
        """Search application logs for potential errors and failures."""

        query = (
            '{namespace="devsecops"} '
            '|~ "(?i)error|exception|failed|fatal|panic|timeout"'
        )

        return query_loki(
            query=query,
            minutes=minutes,
            limit=limit
        )


    @mcp.tool()
    @safe_tool
    def get_service_logs(
        service: str,
        minutes: int = 30,
        limit: int = 50
    ) -> list[dict]:
        """Retrieve historical logs for a specific application service."""

        if service not in ALLOWED_SERVICES:
            raise ValueError(
                f"Unsupported service: {service}"
            )

        query = (
            '{namespace="devsecops",'
            f'app="{service}"'
            '}'
        )

        return query_loki(
            query=query,
            minutes=minutes,
            limit=limit
        )
