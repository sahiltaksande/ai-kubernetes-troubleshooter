import asyncio
import json
import sys

from pathlib import Path
from datetime import datetime, timezone


PROJECT_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(PROJECT_ROOT))

from agents.mcp_client import MCPClient, ALLOWED_TOOLS
from agents.sre_agent import SREAgent
from agents.tool_selector import select_tools
from agents.context_accounting import json_size


OUTPUT_PATH = (
    PROJECT_ROOT
    / ".local"
    / "agent-evaluation"
    / "benchmarks"
    / "tool-selection-result.json"
)


SCENARIOS = {
    "memory": "Investigate OOMKilled container.",
    "crashloop": "Investigate CrashLoopBackOff.",
    "image_pull": "Investigate ImagePullBackOff.",
    "cpu": "Investigate CPU throttling.",
    "scheduling": "Investigate unschedulable pod.",
    "readiness": "Investigate readiness probe failure.",
    "health": "Perform cluster health check.",
    "recovery": "Verify recovery after OOMKilled.",
    "unknown": "Investigate application problems.",
    "ambiguous": "Investigate OOMKilled and CPU throttling.",
}


def measure_tools(tools):

    serialized = [
        tool.model_dump(mode="json")
        for tool in tools
    ]

    size = json_size(serialized)

    return {
        "schema_bytes": size,
        "estimated_schema_tokens": size // 4,
    }


async def main():

    results = []

    async with MCPClient.connect() as mcp:

        discovered = set(mcp.tools)

        if discovered != ALLOWED_TOOLS:

            raise RuntimeError(
                "Benchmark requires the complete "
                "authorized tool registry."
            )

        full_tools = SREAgent.build_tools(mcp)

        baseline = measure_tools(full_tools)

        for scenario, incident in SCENARIOS.items():

            selection = select_tools(
                incident,
                mcp.tools,
                enabled=True,
            )

            selected = SREAgent.build_tools(
                mcp,
                selection.selected_tools,
            )

            measurement = measure_tools(selected)

            saved_bytes = (
                baseline["schema_bytes"]
                - measurement["schema_bytes"]
            )

            saved_tokens = (
                baseline["estimated_schema_tokens"]
                - measurement["estimated_schema_tokens"]
            )

            reduction = (
                saved_bytes
                / baseline["schema_bytes"]
                * 100
            )

            result = {
                "scenario": scenario,
                **selection.to_dict(),
                "baseline_schema_bytes": (
                    baseline["schema_bytes"]
                ),
                "selected_schema_bytes": (
                    measurement["schema_bytes"]
                ),
                "saved_schema_bytes": saved_bytes,
                "schema_reduction_percent": round(
                    reduction, 6
                ),
                "baseline_estimated_schema_tokens": (
                    baseline["estimated_schema_tokens"]
                ),
                "selected_estimated_schema_tokens": (
                    measurement["estimated_schema_tokens"]
                ),
                "estimated_schema_tokens_saved": (
                    saved_tokens
                ),
            }

            assert saved_bytes >= 0

            assert set(
                selection.selected_tools
            ).issubset(discovered)

            results.append(result)

    specialized = [
        item for item in results
        if item["profile"] != "full"
    ]

    summary = {
        "scenario_count": len(results),
        "specialized_scenario_count": len(specialized),
        "full_fallback_scenario_count": (
            len(results) - len(specialized)
        ),
        "baseline_tool_count": len(discovered),
        "baseline_schema_bytes": (
            baseline["schema_bytes"]
        ),
        "baseline_estimated_schema_tokens": (
            baseline["estimated_schema_tokens"]
        ),
        "mean_specialized_schema_reduction_percent": round(
            sum(
                item["schema_reduction_percent"]
                for item in specialized
            ) / len(specialized),
            6,
        ),
        "maximum_schema_reduction_percent": max(
            item["schema_reduction_percent"]
            for item in results
        ),
        "llm_requests": 0,
        "embedding_requests": 0,
        "mcp_diagnostic_tool_calls": 0,
        "live_quality_validation": "pending",
    }

    artifact = {
        "benchmark": "adaptive_tool_selection",
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "estimation_method": (
            "utf8_bytes_divided_by_4"
        ),
        "summary": summary,
        "scenarios": results,
        "limitations": [
            "Measures serialized SDK tool declarations.",
            "Does not measure actual provider tokenization.",
            "Measures initial selection before expansion.",
            "Does not establish end-to-end cost savings.",
            "Does not establish diagnostic quality.",
            "Scenario averages are not workload weighted.",
        ],
    }

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            artifact,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("\nADAPTIVE TOOL SELECTION BENCHMARK")
    print("=" * 80)

    print(
        f"{'Scenario':<15}"
        f"{'Tools':>8}"
        f"{'Bytes':>12}"
        f"{'Saved':>12}"
        f"{'Reduction':>14}"
        f"{'Est. tokens':>15}"
    )

    print("-" * 80)

    for item in results:

        count = (
            f"{item['selected_tool_count']}"
            f"/{item['available_tool_count']}"
        )

        print(
            f"{item['scenario']:<15}"
            f"{count:>8}"
            f"{item['selected_schema_bytes']:>12}"
            f"{item['saved_schema_bytes']:>12}"
            f"{item['schema_reduction_percent']:>13.2f}%"
            f"{item['estimated_schema_tokens_saved']:>15}"
        )

    print("\nSUMMARY")

    print(
        json.dumps(
            summary,
            indent=2,
        )
    )

    print(f"\nArtifact: {OUTPUT_PATH}")


if __name__ == "__main__":

    asyncio.run(main())
