import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


SERVER_PATH = Path(__file__).resolve().parent / "server.py"

SENSITIVE_VALUES = [
    "SyntheticPassword123",
    "SyntheticApiKey456",
    "SyntheticToken789",
    "SyntheticDBPassword",
    "synthetic@example.com"
]

EXPECTED_EVIDENCE = [
    "ERROR: Database authentication failed",
    "ERROR: Connection timeout after 30 seconds"
]


def verify_redaction(source, payload):

    print(f"\n=== {source} ===")

    passed = True

    for index, secret in enumerate(SENSITIVE_VALUES, start=1):

        if secret in payload:
            print(f"FAIL: Sensitive value {index} exposed")
            passed = False
        else:
            print(f"PASS: Sensitive value {index} not exposed")

    for evidence in EXPECTED_EVIDENCE:

        if evidence in payload:
            print(f"PASS: Preserved: {evidence}")
        else:
            print(f"FAIL: Missing diagnostic evidence: {evidence}")
            passed = False

    if "[REDACTED" in payload:
        print("PASS: Redaction marker present")
    else:
        print("FAIL: Redaction marker missing")
        passed = False

    return passed


async def main():

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_PATH)]
    )

    results = []

    with open(
        ".local/redaction-integration-debug.log",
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

                # Direct Kubernetes container logs
                kubernetes_result = await session.call_tool(
                    "get_pod_logs",
                    arguments={
                        "pod_name": "sre-redaction-test",
                        "container": "redaction-test",
                        "tail_lines": 20,
                        "previous": False
                    }
                )

                if kubernetes_result.is_error:
                    print("FAIL: Kubernetes MCP tool returned an error")
                    results.append(False)
                else:
                    results.append(
                        verify_redaction(
                            "KUBERNETES MCP",
                            kubernetes_result.model_dump_json()
                        )
                    )

                # Historical logs from Loki
                loki_result = await session.call_tool(
                    "get_recent_logs",
                    arguments={
                        "minutes": 15,
                        "limit": 100
                    }
                )

                if loki_result.is_error:
                    print("FAIL: Loki MCP tool returned an error")
                    results.append(False)
                else:
                    results.append(
                        verify_redaction(
                            "LOKI MCP",
                            loki_result.model_dump_json()
                        )
                    )

    passed = sum(results)
    failed = len(results) - passed

    print("\n" + "=" * 50)
    print("REDACTION INTEGRATION TEST SUMMARY")
    print("=" * 50)
    print(f"Total sources: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    asyncio.run(main())
