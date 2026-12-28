import json
import os
import sys
import time

from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agents.tool_validator import (
    ToolArgumentValidator,
    ToolArgumentError
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SERVER_PATH = PROJECT_ROOT / "mcp-server" / "server.py"

LOCAL_DIR = PROJECT_ROOT / ".local"

ALLOWED_ENV_VARS = (
    "K8S_AUTH_MODE",
    "MCP_KUBECONFIG",
    "KUBERNETES_SERVICE_HOST",
    "KUBERNETES_SERVICE_PORT",
    "PROMETHEUS_URL",
    "LOKI_URL",
    "ALERTMANAGER_URL"
)

ALLOWED_TOOLS = frozenset({
    "list_pods",
    "get_pod_details",
    "list_deployments",
    "get_pod_events",
    "get_pod_logs",
    "list_statefulsets",
    "get_pod_cpu_usage",
    "get_container_cpu_throttling",
    "get_pod_memory_usage",
    "get_container_restarts",
    "get_active_alerts",
    "get_recent_logs",
    "get_error_logs",
    "get_service_logs",
    "get_alertmanager_alerts",
    "get_alert_groups"
})

MAX_RESULT_BYTES = 65536


def build_server_environment() -> dict[str, str]:

    env = {
        name: os.environ[name]
        for name in ALLOWED_ENV_VARS
        if name in os.environ
    }

    env.setdefault("K8S_AUTH_MODE", "local")

    env.setdefault(
        "MCP_KUBECONFIG",
        str(LOCAL_DIR / "mcp-kubeconfig.yaml")
    )

    env["PYTHONUNBUFFERED"] = "1"

    return env


class MCPClient:

    def __init__(self, session: ClientSession):

        self.session = session
        self.tools = {}
        self.validators = {}

    @classmethod
    @asynccontextmanager
    async def connect(cls):

        LOCAL_DIR.mkdir(parents=True, exist_ok=True)

        params = StdioServerParameters(
            command=sys.executable,
            args=[str(SERVER_PATH)],
            cwd=str(PROJECT_ROOT),
            env=build_server_environment()
        )

        log_path = LOCAL_DIR / "agent-mcp-debug.log"

        with log_path.open("a", encoding="utf-8") as log:

            async with stdio_client(
                params,
                errlog=log
            ) as (read, write):

                async with ClientSession(
                    read,
                    write,
                    read_timeout_seconds=30.0
                ) as session:

                    await session.initialize()

                    client = cls(session)

                    await client.discover_tools()

                    yield client

    async def discover_tools(self) -> list[dict]:

        result = await self.session.list_tools()

        if result.next_cursor:
            raise RuntimeError(
                "Unexpected paginated MCP tool registry."
            )

        tools = {
            tool.name: {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": tool.input_schema
            }
            for tool in result.tools
            if tool.name in ALLOWED_TOOLS
        }

        validators = {
            name: ToolArgumentValidator(
                tool["input_schema"]
            )
            for name, tool in tools.items()
        }

        self.tools = tools
        self.validators = validators

        return list(self.tools.values())

    @staticmethod
    def extract_result(result):

        if result.structured_content is not None:

            data = result.structured_content

            if isinstance(data, dict) and set(data) == {"result"}:
                return data["result"]

            return data

        items = []

        for item in result.content:

            if item.type != "text":
                continue

            try:
                items.append(json.loads(item.text))
            except json.JSONDecodeError:
                items.append(item.text)

        if not items:
            raise ValueError(
                "No supported MCP result content."
            )

        if len(items) == 1:
            return items[0]

        return items

    async def call_tool(
        self,
        name: str,
        arguments: dict | None = None
    ) -> dict:

        if name not in ALLOWED_TOOLS or name not in self.tools:
            raise ValueError(
                "MCP tool is not authorized."
            )

        started = time.perf_counter()

        data = None
        error = None

        try:

            validator = self.validators.get(name)

            if validator is None:
                raise ToolArgumentError(
                    "Tool validator is unavailable."
                )

            validated_arguments = validator.validate(
                arguments
            )

            # Execution is permitted only after validation.
            result = await self.session.call_tool(
                name,
                arguments=validated_arguments,
                read_timeout_seconds=30.0
            )

            if result.is_error:

                error = "Diagnostic tool returned an error."

            else:

                data = self.extract_result(result)

                size = len(
                    json.dumps(data, ensure_ascii=False)
                    .encode("utf-8")
                )

                if size > MAX_RESULT_BYTES:

                    data = None
                    error = (
                        "Diagnostic result exceeded size limit."
                    )

        except ToolArgumentError:

            data = None
            error = "Tool arguments failed validation."

        except Exception:

            data = None
            error = "MCP tool execution failed."

        return {
            "tool": name,
            "success": error is None,
            "data": data,
            "error": error,
            "latency_ms": round(
                (time.perf_counter() - started) * 1000,
                2
            )
        }
