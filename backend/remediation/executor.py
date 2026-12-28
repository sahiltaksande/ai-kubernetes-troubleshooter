import os

from datetime import datetime, timezone
from pathlib import Path

from kubernetes import client, config

from backend.remediation.policy import RemediationRequest


ROOT = Path(__file__).resolve().parents[2]


def execute_remediation(request: RemediationRequest):

    request = RemediationRequest.model_validate(
        request.model_dump()
    )

    if os.getenv("SRE_REMEDIATION_ENABLED") != "true":
        raise RuntimeError("Remediation execution disabled")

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
            name=request.deployment,
            namespace=request.namespace,
            _request_timeout=15,
        )

        containers = {
            item.name: item.image
            for item in deployment.spec.template.spec.containers
        }

        metadata = {
            "resourceVersion": deployment.metadata.resource_version
        }

        if request.action == "update_image":

            if request.container not in containers:
                raise ValueError("Container not found")

            patch = {
                "metadata": metadata,
                "spec": {
                    "template": {
                        "spec": {
                            "containers": [
                                {
                                    "name": request.container,
                                    "image": request.image,
                                }
                            ]
                        }
                    }
                }
            }

        else:

            patch = {
                "metadata": metadata,
                "spec": {
                    "template": {
                        "metadata": {
                            "annotations": {
                                "kubectl.kubernetes.io/restartedAt":
                                    datetime.now(timezone.utc).isoformat()
                            }
                        }
                    }
                }
            }

        updated = api.patch_namespaced_deployment(
            name=request.deployment,
            namespace=request.namespace,
            body=patch,
            _request_timeout=15,
        )

        return {
            "action": request.action,
            "deployment": request.deployment,
            "namespace": request.namespace,
            "previous_images": containers,
            "current_images": {
                item.name: item.image
                for item in updated.spec.template.spec.containers
            },
            "generation": updated.metadata.generation,
            "status": "patch_accepted",
        }
