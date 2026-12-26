import httpx
from mcp.server.mcpserver.exceptions import ToolError

from kubernetes.client.exceptions import ApiException
from security.error_handler import safe_tool


SECRET = "SyntheticSecret123"

request = httpx.Request(
    "GET",
    f"http://localhost:9090/api?token={SECRET}"
)

cases = [
    (
        "Kubernetes authentication",
        ApiException(status=401, reason=SECRET),
        "Kubernetes authentication failed."
    ),
    (
        "Kubernetes permission",
        ApiException(status=403, reason=SECRET),
        "Kubernetes permission denied."
    ),
    (
        "Kubernetes resource missing",
        ApiException(status=404, reason=SECRET),
        "Requested Kubernetes resource not found."
    ),
    (
        "Kubernetes rate limiting",
        ApiException(status=429, reason=SECRET),
        "Kubernetes API rate limit exceeded."
    ),
    (
        "Observability timeout",
        httpx.ReadTimeout(SECRET, request=request),
        "Observability API request timed out."
    ),
    (
        "Observability connection failure",
        httpx.ConnectError(SECRET, request=request),
        "Observability service is unreachable."
    ),
    (
        "Observability HTTP failure",
        httpx.HTTPStatusError(
            SECRET,
            request=request,
            response=httpx.Response(
                500,
                request=request,
                text=SECRET
            )
        ),
        "Observability API request failed."
    ),
    (
        "Unexpected exception",
        ValueError(SECRET),
        "Diagnostic tool execution failed."
    )
]

passed = 0
failed = 0

for name, error, expected in cases:

    @safe_tool
    def failing_tool():
        raise error

    try:
        failing_tool()

    except ToolError as result:

        if str(result) == expected and SECRET not in str(result):
            print(f"PASS: {name}")
            passed += 1
        else:
            print(f"FAIL: {name}")
            failed += 1

    else:
        print(f"FAIL: {name} did not raise an error")
        failed += 1


@safe_tool
def healthy_tool():
    return {"status": "healthy"}


if healthy_tool() == {"status": "healthy"}:
    print("PASS: Successful response preserved")
    passed += 1
else:
    print("FAIL: Successful response modified")
    failed += 1


print("\nERROR HANDLER TEST SUMMARY")
print(f"Total tests: {passed + failed}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

raise SystemExit(1 if failed else 0)
