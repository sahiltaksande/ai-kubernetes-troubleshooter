from security.error_handler import safe_tool
from mcp.server.mcpserver import MCPServer
from kubernetes import client
from security.redaction import redact_text
from configuration.kubernetes_auth import configure_kubernetes
from tools.prometheus_tools import register_prometheus_tools
from tools.loki_tools import register_loki_tools
from tools.alertmanager_tools import register_alertmanager_tools


# --------------------------------------------------
# MCP Server Initialization
# --------------------------------------------------

mcp = MCPServer(
    name="ai-sre-platform",
    version="0.2.0",
    description="Read-only Kubernetes diagnostic tools for AI SRE"
)


# --------------------------------------------------
# Kubernetes Configuration
# --------------------------------------------------

configure_kubernetes()

core_api = client.CoreV1Api()
apps_api = client.AppsV1Api()

NAMESPACE = "devsecops"
TIMEOUT = 15


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def get_container_status(status):
    state = status.state

    if state and state.waiting:
        reason = state.waiting.reason
        message = state.waiting.message

    elif state and state.terminated:
        reason = state.terminated.reason
        message = state.terminated.message

    elif state and state.running:
        reason = "Running"
        message = None

    else:
        reason = "Unknown"
        message = None

    last_terminated = (
        status.last_state.terminated
        if status.last_state
        else None
    )

    current_terminated = (
        state.terminated if state else None
    )

    return {
        "name": status.name,
        "ready": status.ready,
        "restart_count": status.restart_count,
        "reason": reason,
        "message": redact_text(message),
        "exit_code": (
            current_terminated.exit_code
            if current_terminated else None
        ),
        "last_termination": (
            {
                "reason": last_terminated.reason,
                "exit_code": last_terminated.exit_code,
                "message": redact_text(
                    last_terminated.message
                ),
                "started_at": (
                    last_terminated.started_at.isoformat()
                    if last_terminated.started_at else None
                ),
                "finished_at": (
                    last_terminated.finished_at.isoformat()
                    if last_terminated.finished_at else None
                )
            }
            if last_terminated else None
        )
    }


# --------------------------------------------------
# Tool 1: List Pods
# --------------------------------------------------

@mcp.tool()
@safe_tool
def list_pods() -> list[dict]:
    """List Kubernetes pods and their container health."""

    pods = core_api.list_namespaced_pod(
        namespace=NAMESPACE,
        _request_timeout=TIMEOUT
    )

    return [
        {
            "name": pod.metadata.name,
            "namespace": pod.metadata.namespace,
            "phase": pod.status.phase,
            "node": pod.spec.node_name,
            "containers": [
                get_container_status(status)
                for status in pod.status.container_statuses or []
            ]
        }
        for pod in pods.items
    ]


# --------------------------------------------------
# Tool 2: Get Pod Details
# --------------------------------------------------

@mcp.tool()
@safe_tool
def get_pod_details(pod_name: str) -> dict:
    """Inspect a specific Kubernetes pod for failures."""

    pod = core_api.read_namespaced_pod(
        name=pod_name,
        namespace=NAMESPACE,
        _request_timeout=TIMEOUT
    )

    return {
        "name": pod.metadata.name,
        "namespace": pod.metadata.namespace,
        "phase": pod.status.phase,
        "node": pod.spec.node_name,
        "images": [
            {
                "container": container.name,
                "image": container.image
            }
            for container in pod.spec.containers
        ],
        "containers": [
            get_container_status(status)
            for status in pod.status.container_statuses or []
        ],
        "resources": [
            {
                "container": container.name,
                "requests": dict(
                    container.resources.requests or {}
                ) if container.resources else {},
                "limits": dict(
                    container.resources.limits or {}
                ) if container.resources else {}
            }
            for container in pod.spec.containers
        ],
        "conditions": [
            {
                "type": condition.type,
                "status": condition.status,
                "reason": condition.reason,
                "message": redact_text(condition.message)
            }
            for condition in pod.status.conditions or []
        ]
    }


# --------------------------------------------------
# Tool 3: List Deployments
# --------------------------------------------------

@mcp.tool()
@safe_tool
def list_deployments() -> list[dict]:
    """List Kubernetes deployments and replica availability."""

    deployments = apps_api.list_namespaced_deployment(
        namespace=NAMESPACE,
        _request_timeout=TIMEOUT
    )

    return [
        {
            "name": deployment.metadata.name,
            "namespace": deployment.metadata.namespace,
            "desired_replicas": deployment.spec.replicas,
            "ready_replicas": (
                deployment.status.ready_replicas or 0
            ),
            "available_replicas": (
                deployment.status.available_replicas or 0
            ),
            "unavailable_replicas": (
                deployment.status.unavailable_replicas or 0
            )
        }
        for deployment in deployments.items
    ]


# --------------------------------------------------
# Tool 4: Get Pod Events
# --------------------------------------------------

@mcp.tool()
@safe_tool
def get_pod_events(pod_name: str) -> list[dict]:
    """Retrieve Kubernetes events associated with a specific pod."""

    events = core_api.list_namespaced_event(
        namespace=NAMESPACE,
        field_selector=(
            f"involvedObject.kind=Pod,"
            f"involvedObject.name={pod_name}"
        ),
        _request_timeout=TIMEOUT
    )

    return [
        {
            "type": event.type,
            "reason": event.reason,
            "message": redact_text(event.message),
            "count": event.count,
            "first_timestamp": (
                str(event.first_timestamp)
                if event.first_timestamp else None
            ),
            "last_timestamp": (
                str(event.last_timestamp)
                if event.last_timestamp else None
            )
        }
        for event in events.items
    ]


# --------------------------------------------------
# Tool 5: Get Pod Logs
# --------------------------------------------------

@mcp.tool()
@safe_tool
def get_pod_logs(
    pod_name: str,
    container: str,
    tail_lines: int = 50,
    previous: bool = False
) -> dict:
    """Retrieve recent logs from a Kubernetes pod container."""

    # Limit response size to control future LLM token usage
    tail_lines = max(1, min(tail_lines, 200))

    logs = core_api.read_namespaced_pod_log(
        name=pod_name,
        namespace=NAMESPACE,
        container=container,
        tail_lines=tail_lines,
        previous=previous,
        timestamps=True,
        limit_bytes=16384,
        _request_timeout=TIMEOUT
    )

    return {
        "pod": pod_name,
        "container": container,
        "previous": previous,
        "logs": redact_text(logs)
    }


# --------------------------------------------------
# Tool 6: List StatefulSets
# --------------------------------------------------

@mcp.tool()
@safe_tool
def list_statefulsets() -> list[dict]:
    """List StatefulSets and their replica availability."""

    statefulsets = apps_api.list_namespaced_stateful_set(
        namespace=NAMESPACE,
        _request_timeout=TIMEOUT
    )

    return [
        {
            "name": sts.metadata.name,
            "namespace": sts.metadata.namespace,
            "desired_replicas": sts.spec.replicas,
            "ready_replicas": sts.status.ready_replicas or 0,
            "current_replicas": sts.status.current_replicas or 0,
            "updated_replicas": sts.status.updated_replicas or 0
        }
        for sts in statefulsets.items
    ]


# --------------------------------------------------
# Start MCP Server
# --------------------------------------------------

register_prometheus_tools(mcp)
register_loki_tools(mcp)
register_alertmanager_tools(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio")
