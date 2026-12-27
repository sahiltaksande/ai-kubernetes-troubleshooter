import asyncio
import json

from unittest.mock import patch

from agents.mcp_client import (
    MCPClient,
    ALLOWED_TOOLS,
    build_server_environment
)


async def main():

    passed = 0

    with patch.dict("os.environ", {
        "GEMINI_API_KEY": "synthetic-test-key",
        "AWS_ACCESS_KEY_ID": "synthetic-test-id",
        "AWS_SECRET_ACCESS_KEY": "synthetic-test-secret"
    }):

        env = build_server_environment()

        assert "GEMINI_API_KEY" not in env
        assert "AWS_ACCESS_KEY_ID" not in env
        assert "AWS_SECRET_ACCESS_KEY" not in env

    print("PASSED: Explicit environment allowlist.")
    passed += 1

    async with MCPClient.connect() as client:

        print("\nMCP connection established.")

        assert set(client.tools) == ALLOWED_TOOLS

        print(f"PASSED: Discovered {len(client.tools)} authorized tools.")
        passed += 1

        for tool in client.tools.values():
            assert isinstance(tool["input_schema"], dict)

        print("PASSED: Tool input schemas available.")
        passed += 1

        result = await client.call_tool("list_pods")

        assert result["success"], result["error"]
        assert isinstance(result["data"], list)
        assert result["data"]

        print("\nPod inventory:")

        for pod in result["data"]:
            print(f"  {pod['name']}: {pod['phase']}")

        print(f"Tool latency: {result['latency_ms']} ms")
        print("PASSED: Kubernetes tool execution.")
        passed += 1

        result = await client.call_tool("get_active_alerts")

        assert result["success"], result["error"]
        assert isinstance(result["data"], list)

        print("\nActive alerts:", len(result["data"]))
        print("PASSED: Prometheus tool execution.")
        passed += 1

        try:
            await client.call_tool("delete_pod", {
                "pod_name": "postgres-0"
            })
        except ValueError:
            print("PASSED: Unauthorized tool rejected.")
            passed += 1
        else:
            raise AssertionError("Unauthorized tool accepted.")

        result = await client.call_tool(
            "get_pod_details",
            {"pod_name": "sre-nonexistent-test-pod"}
        )

        assert not result["success"]
        assert result["data"] is None
        assert result["error"] == (
            "Diagnostic tool returned an error."
        )

        print("PASSED: Safe tool error handling.")
        passed += 1

        result = await client.call_tool("list_deployments")

        assert result["success"], result["error"]

        print("PASSED: Session remains usable after tool error.")
        passed += 1

    print("PASSED: MCP session closed.")
    passed += 1

    print("\n" + "=" * 50)
    print("MCP CLIENT INTEGRATION TEST SUMMARY")
    print("=" * 50)
    print(f"Passed: {passed}")
    print(f"Failed: {9 - passed}")


if __name__ == "__main__":
    asyncio.run(main())
