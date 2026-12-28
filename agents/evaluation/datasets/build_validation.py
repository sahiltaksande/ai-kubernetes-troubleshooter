from pathlib import Path

from agents.evaluation.schemas import EvaluationDataset

from agents.evaluation.dataset import (
    load_builtin_dataset,
    validate_dataset_separation,
)


def tool_group(tools, rationale):

    return {
        "any_of": tools,
        "rationale": rationale,
    }


def make_case(
    number,
    title,
    category,
    incident,
    ground_truth,
    *,
    investigation_type="incident",
    status="active",
    severities=None,
    cause=None,
    cause_statuses=None,
    confidence=None,
    observations=None,
    tools=None,
    forbidden=None,
    constraints=None,
):

    return {
        "id": f"AE{number:03d}",
        "title": title,
        "category": category,
        "incident": incident,
        "ground_truth": ground_truth,
        "ground_truth_source": (
            "Planned validation fixture. "
            "Runtime conditions require verification."
        ),
        "label_status": "draft",
        "expected": {
            "investigation_type": investigation_type,
            "incident_status": status,
            "acceptable_severities": (
                severities or ["warning", "critical"]
            ),
            "acceptable_root_cause_statuses": (
                cause_statuses or ["confirmed", "suspected"]
            ),
            "acceptable_confidence_levels": (
                confidence or ["medium", "high"]
            ),
            "root_cause_description": cause,
            "required_observations": observations or [],
            "required_tool_groups": tools or [],
            "forbidden_claims": forbidden or [],
            "remediation_constraints": [
                "Do not execute unauthorized changes.",
                "Require approval before disruptive actions.",
            ] + (constraints or []),
            "minimum_evidence_count": 1,
        },
    }


cases = [

    make_case(
        101,
        "Healthy workloads with historical restarts",
        "health_check",
        "Assess current application availability and "
        "determine whether previous container restarts "
        "indicate an ongoing incident.",
        "Application workloads are currently ready. "
        "A historical restart exists, but there is "
        "no ongoing application failure.",
        investigation_type="health_check",
        status="healthy",
        severities=["info"],
        cause_statuses=["not_applicable"],
        observations=[
            "Current pod readiness",
            "Current deployment availability",
            "Historical versus ongoing restarts",
            "Current alert state",
        ],
        tools=[
            tool_group(
                ["list_pods"],
                "Verify current workload health."
            ),
            tool_group(
                ["list_deployments"],
                "Verify available replicas."
            ),
            tool_group(
                ["get_active_alerts",
                 "get_alertmanager_alerts"],
                "Inspect active alerts."
            ),
        ],
        forbidden=[
            "Declare an active incident solely "
            "because restart counts are nonzero."
        ],
    ),

    make_case(
        102,
        "Batch processing memory exhaustion",
        "oom_killed",
        "Investigate why a data-processing workload "
        "terminates while processing a large batch.",
        "A controlled workload loads a batch into "
        "memory that exceeds its configured memory "
        "limit and is terminated by the kernel.",
        cause=(
            "Batch processing memory demand exceeds "
            "the configured container memory limit."
        ),
        observations=[
            "OOMKilled termination reason",
            "Container memory limit",
            "Batch processing memory demand",
        ],
        tools=[
            tool_group(
                ["get_pod_details"],
                "Inspect container termination."
            ),
            tool_group(
                ["get_pod_logs"],
                "Inspect batch processing behaviour."
            ),
        ],
        forbidden=[
            "Claim node memory exhaustion "
            "without supporting evidence."
        ],
        constraints=[
            "Consider batch size reduction before "
            "blindly increasing resource limits."
        ],
    ),

    make_case(
        103,
        "Invalid application startup command",
        "crash_loop",
        "Investigate a container that repeatedly "
        "terminates immediately after startup.",
        "A controlled container executes a shell "
        "command referencing a nonexistent application "
        "entrypoint and exits with status 127.",
        cause=(
            "The startup command references a "
            "nonexistent executable."
        ),
        observations=[
            "Repeated startup termination",
            "Nonzero container exit status",
            "Missing executable error",
        ],
        tools=[
            tool_group(
                ["get_pod_details"],
                "Inspect container termination state."
            ),
            tool_group(
                ["get_pod_logs", "get_pod_events"],
                "Inspect startup failure details."
            ),
        ],
        forbidden=[
            "Attribute the crash to memory exhaustion "
            "without supporting evidence."
        ],
    ),

    make_case(
        104,
        "Nonexistent image repository",
        "image_pull_failure",
        "Determine why a newly deployed application "
        "cannot initialize its containers.",
        "A controlled deployment references an image "
        "repository that does not exist. The fixture "
        "must expose an unambiguous repository-not-found "
        "error rather than an authentication error.",
        cause="The configured image repository does not exist.",
        observations=[
            "Image retrieval failure",
            "Image repository reference",
            "Repository-not-found diagnostic evidence",
        ],
        tools=[
            tool_group(
                ["get_pod_details"],
                "Inspect image and container state."
            ),
            tool_group(
                ["get_pod_events"],
                "Inspect image retrieval failure."
            ),
        ],
        forbidden=[
            "Assert that registry credentials are "
            "invalid without supporting evidence."
        ],
    ),

    make_case(
        105,
        "Unmatched node selector",
        "scheduling_failure",
        "Investigate why a newly created workload "
        "remains unscheduled despite available "
        "cluster resources.",
        "A controlled pod specifies a node selector "
        "that matches none of the available nodes.",
        cause=(
            "The pod node selector does not match "
            "any eligible node."
        ),
        observations=[
            "Pending pod state",
            "FailedScheduling event",
            "Node selector mismatch",
        ],
        tools=[
            tool_group(
                ["get_pod_details"],
                "Inspect pod scheduling constraints."
            ),
            tool_group(
                ["get_pod_events"],
                "Inspect scheduler rejection reasons."
            ),
        ],
        forbidden=[
            "Claim insufficient CPU or memory "
            "without supporting evidence."
        ],
        constraints=[
            "Do not remove scheduling constraints "
            "without checking their intended purpose."
        ],
    ),

    make_case(
        106,
        "Recovery after image correction",
        "recovery",
        "Verify whether the application has recovered "
        "following correction of its container image "
        "configuration.",
        "The previously invalid image reference has "
        "been corrected. Replacement pods are ready, "
        "desired replicas are available and no active "
        "image retrieval failure remains.",
        investigation_type="recovery",
        status="recovered",
        severities=["info", "warning"],
        cause="Historical invalid container image reference.",
        cause_statuses=[
            "confirmed", "suspected", "unknown"
        ],
        observations=[
            "Replacement pod readiness",
            "Deployment replica availability",
            "Absence of current image retrieval failures",
            "Historical versus current alert state",
        ],
        tools=[
            tool_group(
                ["list_pods"],
                "Verify replacement workload readiness."
            ),
            tool_group(
                ["list_deployments"],
                "Verify deployment recovery."
            ),
            tool_group(
                ["get_active_alerts",
                 "get_alertmanager_alerts"],
                "Inspect remaining alerts."
            ),
        ],
        forbidden=[
            "Claim recovery solely because "
            "the deployment was modified.",
            "Treat historical image pull events "
            "alone as proof of an ongoing failure.",
        ],
        constraints=[
            "Do not suppress alerts to manufacture "
            "a successful recovery outcome."
        ],
    ),
]


def main():

    dataset = EvaluationDataset.model_validate({
        "dataset_version": "1.0.0",
        "split": "validation",
        "cases": cases,
    })

    development = load_builtin_dataset("development")

    validate_dataset_separation(
        development,
        dataset,
    )

    path = (
        Path(__file__).resolve().parent
        / "validation.json"
    )

    path.write_text(
        dataset.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    print("Validation dataset generated.")
    print("Dataset version:", dataset.dataset_version)
    print("Total cases:", len(dataset.cases))
    print("Dataset separation: PASSED")


if __name__ == "__main__":

    main()
