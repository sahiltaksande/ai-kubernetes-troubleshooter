import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


SERVER_PATH = Path(__file__).resolve().parent / "server.py"

server_params = StdioServerParameters(
    command=sys.executable,
    args=[str(SERVER_PATH)]
)


async def call_tool(session, name, arguments=None):

    result = await session.call_tool(
        name,
        arguments=arguments or {}
    )

    if result.is_error:
        raise RuntimeError(result.model_dump_json())

    if result.structured_content is not None:
        data = result.structured_content
    else:
        data = json.loads(result.content[0].text)

    if isinstance(data, dict) and "result" in data:
        data = data["result"]

    return data


def display(title, data):

    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)
    print(json.dumps(data, indent=2))


async def main():

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(
            read,
            write,
            read_timeout_seconds=30.0
        ) as session:

            await session.initialize()

            print("MCP incident investigation started")

            # 1. Discover faulty pod

            pods = await call_tool(session, "list_pods")

            faulty_pods = [
                pod for pod in pods
                if pod["name"].startswith(
                    "sre-test-imagepull-"
                )
                and any(
                    container["reason"] in {
                        "ErrImagePull",
                        "ImagePullBackOff"
                    }
                    for container in pod["containers"]
                )
            ]

            if not faulty_pods:
                raise RuntimeError(
                    "No simulated image pull failure found"
                )

            pod_name = faulty_pods[0]["name"]

            display("FAULTY POD DISCOVERED", faulty_pods)

            # 2. Inspect pod details

            details = await call_tool(
                session,
                "get_pod_details",
                {"pod_name": pod_name}
            )

            display("POD DETAILS", details)

            # 3. Retrieve Kubernetes events

            events = await call_tool(
                session,
                "get_pod_events",
                {"pod_name": pod_name}
            )

            display("KUBERNETES EVENTS", events)

            # 4. Check deployment availability

            deployments = await call_tool(
                session,
                "list_deployments"
            )

            display(
                "AFFECTED DEPLOYMENT",
                [
                    deployment
                    for deployment in deployments
                    if deployment["name"] ==
                    "sre-test-imagepull"
                ]
            )

            # 5. Retrieve Prometheus alerts

            alerts = await call_tool(
                session,
                "get_active_alerts"
            )

            display("PROMETHEUS ALERTS", alerts)

            # 6. Retrieve Alertmanager alerts

            manager_alerts = await call_tool(
                session,
                "get_alertmanager_alerts"
            )

            display("ALERTMANAGER ALERTS", manager_alerts)

            # 7. Retrieve grouped alerts

            groups = await call_tool(
                session,
                "get_alert_groups"
            )

            display("ALERT GROUPS", groups)

            print("\nIncident evidence collection completed")


if __name__ == "__main__":
    asyncio.run(main())
