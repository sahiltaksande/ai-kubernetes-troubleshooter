import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).resolve().parent / "server.py")]
    )

    with open(
        ".local/mcp-error-test.log",
        "w",
        encoding="utf-8"
    ) as log:

        async with stdio_client(params, errlog=log) as (read, write):

            async with ClientSession(
                read,
                write,
                read_timeout_seconds=30.0
            ) as session:

                await session.initialize()

                result = await session.call_tool(
                    "get_pod_details",
                    arguments={
                        "pod_name": "sre-nonexistent-test-pod"
                    }
                )

                payload = result.model_dump_json()

                assert result.is_error, "Expected MCP error"

                assert (
                    "Requested Kubernetes resource not found."
                    in payload
                ), "Expected sanitized error message"

                for forbidden in [
                    "HTTP response headers",
                    "HTTP response body",
                    "Traceback",
                    "ApiException",
                    "Authorization"
                ]:
                    assert forbidden not in payload, (
                        f"Unexpected error detail: {forbidden}"
                    )

                print("PASS: MCP error correctly reported")
                print("PASS: Safe error message preserved")
                print("PASS: Raw exception details not exposed")

                healthy = await session.call_tool(
                    "list_pods",
                    arguments={}
                )

                assert not healthy.is_error

                print("PASS: MCP session remains operational")

    print("\nTotal tests: 4")
    print("Passed: 4")
    print("Failed: 0")


if __name__ == "__main__":
    asyncio.run(main())
