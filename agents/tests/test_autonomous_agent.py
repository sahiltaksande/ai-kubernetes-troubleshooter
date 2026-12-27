import asyncio
import json

from agents.sre_agent import SREAgent


async def main():

    agent = SREAgent()

    incident = (
        "Investigate active incidents in the monitored "
        "Kubernetes namespace. Identify affected resources, "
        "determine the most likely root cause using actual "
        "diagnostic evidence, and recommend remediation "
        "and recovery verification steps."
    )

    print("Starting autonomous SRE investigation...")
    print("Gemini is independently selecting diagnostic tools.")
    print("Please wait...\n", flush=True)

    try:
        result = await agent.investigate(incident)
    finally:
        await agent.provider.client.aio.aclose()

    print("=" * 60)
    print("INVESTIGATION RESULT")
    print("=" * 60)

    print("Provider:", result["provider"])
    print("Model:", result["model"])
    print("Status:", result["status"])
    print("Stop reason:", result["stop_reason"])

    print("\n--- EXECUTION TRACE ---")
    for entry in result["trace"]:
        print(json.dumps(entry))

    print("\n--- DIAGNOSTIC REPORT ---")
    print(result["report"] or "No final report generated.")

    print("\n--- EVIDENCE REFERENCES ---")
    print(json.dumps(result["evidence"], indent=2))

    print("\n--- INVESTIGATION METRICS ---")
    print(json.dumps(result["metrics"], indent=2))

    if result["status"] == "completed":
        print("\nPASSED: Investigation execution completed.")
        print("Diagnostic accuracy requires separate evaluation.")
    else:
        print("\nINCOMPLETE: Investigation requires review.")


if __name__ == "__main__":
    asyncio.run(main())
