from google.genai import types

from agents.providers.gemini import GeminiProvider
from agents.configuration.gemini_settings import gemini_settings
from agents.schemas import IncidentReport
from agents.schema_adapter import build_gemini_report_schema
from agents.report_validator import validate_report


def main():

    provider = GeminiProvider()

    evidence = [
        {
            "id": "E1",
            "tool": "list_pods",
            "data": {
                "name": "test-pod",
                "namespace": "devsecops",
                "phase": "Pending",
                "reason": "ImagePullBackOff"
            }
        },
        {
            "id": "E2",
            "tool": "get_pod_events",
            "data": {
                "reason": "Failed",
                "message": (
                    "Failed to pull image "
                    "nginx:sre-nonexistent-test-tag: "
                    "manifest unknown"
                )
            }
        }
    ]

    prompt = f"""
    Generate a structured Kubernetes incident report
    using only the following synthetic diagnostic evidence:

    {evidence}

    Requirements:
    - Reference only evidence E1 and E2.
    - Distinguish observations from conclusions.
    - Recommend a verified image version or digest.
    - Do not claim remediation was executed.
    - Disclose that application health was not verified.
    - Do not invent additional evidence.
    """

    try:

        response = provider.client.models.generate_content(
            model=gemini_settings.model_id,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=gemini_settings.max_tokens,
                response_mime_type="application/json",
                response_schema=build_gemini_report_schema()
            )
        )

        if not response.text:
            raise RuntimeError("Empty structured response.")

        report = IncidentReport.model_validate_json(
            response.text
        )

        validate_report(report, evidence)

        assert report.incident_status == "active"
        assert report.investigation_type == "incident"
        assert report.root_cause is not None

        print("\nSTRUCTURED INCIDENT REPORT")
        print("=" * 60)
        print(report.model_dump_json(indent=2))

        usage = response.usage_metadata

        if usage:
            print("\nTOKEN USAGE")
            print("=" * 60)
            print("Input tokens:", usage.prompt_token_count)
            print("Output tokens:", usage.candidates_token_count)
            print("Total tokens:", usage.total_token_count)

        print("\nPASSED: Gemini structured output.")
        print("PASSED: Pydantic schema validation.")
        print("PASSED: Evidence reference validation.")

    finally:
        provider.client.close()


if __name__ == "__main__":
    main()
