import asyncio

from unittest.mock import patch

from agents.mcp_client import MCPClient, ALLOWED_TOOLS


async def main():

    passed = 0

    async with MCPClient.connect() as client:

        assert set(client.tools) == ALLOWED_TOOLS
        assert set(client.validators) == ALLOWED_TOOLS

        print("PASS: All 15 tools have validators.")
        passed += 1

        cases = [
            (
                "Missing required argument",
                "get_pod_details",
                {}
            ),
            (
                "Invalid pod name type",
                "get_pod_details",
                {"pod_name": 123}
            ),
            (
                "Unauthorized namespace argument",
                "list_pods",
                {"namespace": "kube-system"}
            ),
            (
                "Unexpected command argument",
                "list_pods",
                {"command": "kubectl get secrets"}
            ),
            (
                "Invalid log parameter type",
                "get_pod_logs",
                {
                    "pod_name": "postgres-0",
                    "container": "postgres",
                    "tail_lines": "100"
                }
            ),
            (
                "Invalid boolean parameter",
                "get_pod_logs",
                {
                    "pod_name": "postgres-0",
                    "container": "postgres",
                    "previous": "false"
                }
            ),
            (
                "Unexpected Prometheus query",
                "get_active_alerts",
                {"query": "up"}
            ),
            (
                "Unexpected Loki query",
                "get_recent_logs",
                {"query": '{namespace="kube-system"}'}
            ),
            (
                "Non-object arguments",
                "list_pods",
                []
            )
        ]

        with patch.object(
            client.session,
            "call_tool",
            wraps=client.session.call_tool
        ) as transport:

            for description, tool, arguments in cases:

                result = await client.call_tool(
                    tool,
                    arguments
                )

                assert result["success"] is False, description
                assert result["data"] is None, description

                assert result["error"] == (
                    "Tool arguments failed validation."
                ), description

                transport.assert_not_awaited()

                print(f"PASS: {description}")
                passed += 1

            try:

                await client.call_tool(
                    "delete_pod",
                    {"pod_name": "postgres-0"}
                )

            except ValueError:

                transport.assert_not_awaited()

                print("PASS: Unauthorized tool blocked.")
                passed += 1

            else:

                raise AssertionError(
                    "Unauthorized tool accepted."
                )

        valid_cases = [
            ("list_pods", {}),
            ("list_deployments", {}),
            ("get_pod_details", {
                "pod_name": "postgres-0"
            }),
            ("get_active_alerts", {}),
            ("get_pod_logs", {
                "pod_name": "postgres-0",
                "container": "postgres",
                "tail_lines": 5,
                "previous": False
            })
        ]

        for tool, arguments in valid_cases:

            result = await client.call_tool(
                tool,
                arguments
            )

            assert result["success"], (
                tool,
                result["error"]
            )

            print(f"PASS: Valid {tool} execution.")
            passed += 1

    print("\n" + "=" * 55)
    print("LIVE MCP SECURITY TEST SUMMARY")
    print("=" * 55)
    print(f"Passed: {passed}")
    print(f"Failed: {16 - passed}")


if __name__ == "__main__":
    asyncio.run(main())
