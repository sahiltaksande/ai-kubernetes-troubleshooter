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


async def main():

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(
            read,
            write,
            read_timeout_seconds=30.0
        ) as session:

            await session.initialize()

            print("\nMCP connection established successfully")

            tools = await session.list_tools()

            print("\nAVAILABLE MCP TOOLS")
            print("-" * 60)

            for tool in tools.tools:
                print(f"Tool: {tool.name}")

            tests = [
                ("list_pods", {}),

                ("get_pod_details", {
                    "pod_name": "postgres-0"
                }),

                ("list_deployments", {}),

                ("get_pod_events", {
                    "pod_name": "postgres-0"
                }),

                ("get_pod_logs", {
                    "pod_name": "postgres-0",
                    "container": "postgres",
                    "tail_lines": 10,
                    "previous": False
                }),

                ("list_statefulsets", {}),
                ("get_pod_cpu_usage", {}),
                ("get_container_cpu_throttling", {}),
                ("get_pod_memory_usage", {}),
                ("get_container_restarts", {}),
                ("get_active_alerts", {}),
                ("get_recent_logs", {"minutes": 15, "limit": 5}),
                ("get_error_logs", {"minutes": 60, "limit": 10}),
                ("get_service_logs", {"service": "postgres", "minutes": 60, "limit": 10}),
                ("get_alertmanager_alerts", {}),
                ("get_alert_groups", {})
            ]

            passed = 0

            for index, (name, arguments) in enumerate(tests, 1):

                print(f"\nTEST {index}: {name.upper()}")
                print("-" * 60)

                try:
                    result = await session.call_tool(
                        name,
                        arguments=arguments
                    )

                    if result.is_error:
                        print("STATUS: FAILED")
                        print(result.model_dump_json(indent=2))
                        continue

                    if result.structured_content is not None:
                        print(json.dumps(
                            result.structured_content,
                            indent=2
                        ))
                    else:
                        for item in result.content:
                            if item.type == "text":
                                try:
                                    print(json.dumps(
                                        json.loads(item.text),
                                        indent=2
                                    ))
                                except json.JSONDecodeError:
                                    print(item.text)

                    print("\nSTATUS: PASSED")
                    passed += 1

                except Exception as error:
                    print(f"STATUS: FAILED - {error}")

            print("\n" + "=" * 60)
            print("MCP TEST SUMMARY")
            print("=" * 60)
            print(f"Total tests: {len(tests)}")
            print(f"Passed: {passed}")
            print(f"Failed: {len(tests) - passed}")

            if passed != len(tests):
                sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
