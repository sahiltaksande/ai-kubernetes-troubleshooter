import asyncio
import json

from agents.sre_agent import SREAgent


async def main():

    agent = SREAgent()

    incident = (
        "Verify recovery of deployment sre-test-imagepull "
        "in the devsecops namespace after human-approved "
        "remediation of an ImagePullBackOff incident. "
        "Check current pod health, deployment availability "
        "and active alerts. Distinguish historical errors "
        "from current failures. Determine whether recovery "
        "is complete, partial or unsuccessful. "
        "Support your conclusion with actual evidence."
    )

    print("Starting AI recovery verification...\n", flush=True)

    try:
        result = await agent.investigate(incident)
    finally:
        await agent.provider.client.aio.aclose()

    print("Status:", result["status"])
    print("Stop reason:", result["stop_reason"])

    print("\n--- EXECUTION TRACE ---")
    for entry in result["trace"]:
        print(json.dumps(entry))

    print("\n--- RECOVERY REPORT ---")
    print(result["report"] or "No report generated.")

    print("\n--- EVIDENCE REFERENCES ---")
    print(json.dumps(result["evidence"], indent=2))

    print("\n--- INVESTIGATION METRICS ---")
    print(json.dumps(result["metrics"], indent=2))

    if result["status"] == "completed":
        print("\nPASSED: Recovery investigation completed.")
        print("Recovery conclusion requires evidence review.")
    else:
        print("\nINCOMPLETE: Recovery verification requires review.")


if __name__ == "__main__":
    asyncio.run(main())
