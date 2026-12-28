import os

from datetime import datetime, timezone
from pathlib import Path

from kubernetes import client, config


ROOT = Path(__file__).resolve().parents[2]


def verify_recovery(remediation, incident):

    kubeconfig = ROOT / os.environ[
        "SRE_REMEDIATION_KUBECONFIG"
    ]

    with config.new_client_from_config(
        config_file=str(kubeconfig),
        context="sre-remediation-local",
        persist_config=False,
    ) as api_client:

        api = client.AppsV1Api(api_client)

        deployment = api.read_namespaced_deployment(
            name=remediation.deployment,
            namespace=remediation.namespace,
            _request_timeout=15,
        )

    spec = deployment.spec
    status = deployment.status

    desired = spec.replicas or 0
    ready = status.ready_replicas or 0
    available = status.available_replicas or 0
    updated = status.updated_replicas or 0
    total = status.replicas or 0

    generation = deployment.metadata.generation or 0
    observed = status.observed_generation or 0

    expected_generation = (
        remediation.execution_result or {}
    ).get("generation")

    images = {
        container.name: container.image
        for container in spec.template.spec.containers
    }

    checks = {
        "generation_observed": observed >= generation,
        "remediation_generation_preserved": (
            expected_generation is not None
            and generation == expected_generation
        ),
        "desired_replicas_positive": desired > 0,
        "all_replicas_ready": ready == desired,
        "all_replicas_available": available == desired,
        "all_replicas_updated": updated == desired,
        "old_replicas_removed": total == desired,
        "alert_resolved": incident.alert_status == "resolved",
    }

    if remediation.action == "update_image":

        checks["expected_image_deployed"] = (
            images.get(remediation.parameters["container"])
            == remediation.parameters["image"]
        )

    workload_healthy = all(
        value
        for name, value in checks.items()
        if name != "alert_resolved"
    )

    if workload_healthy and checks["alert_resolved"]:
        recovery_status = "recovered"

    elif workload_healthy:
        recovery_status = "partially_recovered"

    else:
        recovery_status = "not_recovered"

    return {
        "status": recovery_status,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "replicas": {
            "desired": desired,
            "ready": ready,
            "available": available,
            "updated": updated,
            "total": total,
        },
        "images": images,
        "generation": generation,
        "observed_generation": observed,
        "alert_status": incident.alert_status,
        "verification_method": "deterministic",
        "llm_requests": 0,
    }
