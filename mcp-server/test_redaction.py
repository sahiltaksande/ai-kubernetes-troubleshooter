from security.redaction import redact_text, redact_data


tests = [
    (
        "Password",
        "password=demoPassword123",
        "demoPassword123"
    ),
    (
        "JSON password",
        '{"password": "demoPassword123"}',
        "demoPassword123"
    ),
    (
        "Bearer token",
        "Authorization: Bearer demo-token-123",
        "demo-token-123"
    ),
    (
        "AWS access key",
        "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE",
        "AKIAIOSFODNN7EXAMPLE"
    ),
    (
        "AWS secret key",
        "AWS_SECRET_ACCESS_KEY=demoSecretKey123",
        "demoSecretKey123"
    ),
    (
        "Database credentials",
        "postgresql://postgres:demoPassword@postgres:5432/app",
        "demoPassword"
    ),
    (
        "API key",
        "api_key=demoApiKey123",
        "demoApiKey123"
    ),
    (
        "JWT token",
        "token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature"
    ),
    (
        "Email address",
        "User email: test@example.com",
        "test@example.com"
    ),
    (
        "Private key",
        "-----BEGIN PRIVATE KEY-----\n"
        "demoPrivateKey\n"
        "-----END PRIVATE KEY-----",
        "demoPrivateKey"
    )
]

passed = 0
failed = 0

for name, original, sensitive in tests:

    result = redact_text(original)

    if sensitive not in result and "[REDACTED" in result:
        print(f"PASS: {name}")
        passed += 1
    else:
        print(f"FAIL: {name}")
        failed += 1


# Verify normal diagnostic evidence is preserved
normal = (
    "ImagePullBackOff: nginx:test-tag not found. "
    "Deployment has 0 available replicas."
)

if redact_text(normal) == normal:
    print("PASS: Diagnostic evidence preserved")
    passed += 1
else:
    print("FAIL: Diagnostic evidence preserved")
    failed += 1


# Verify nested data redaction
nested = {
    "pod": "postgres-0",
    "restart_count": 4,
    "events": [
        {"message": "password=demoNestedPassword"}
    ]
}

result = redact_data(nested)

if (
    "demoNestedPassword" not in str(result)
    and result["pod"] == "postgres-0"
    and result["restart_count"] == 4
):
    print("PASS: Nested data redaction")
    passed += 1
else:
    print("FAIL: Nested data redaction")
    failed += 1


print("=" * 50)
print("REDACTION TEST SUMMARY")
print("=" * 50)
print(f"Total tests: {passed + failed}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

raise SystemExit(1 if failed else 0)
