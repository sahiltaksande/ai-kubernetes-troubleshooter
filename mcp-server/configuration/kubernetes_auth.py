import os
import sys
from pathlib import Path

from kubernetes import config


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def configure_kubernetes():

    mode = os.getenv("K8S_AUTH_MODE", "local").strip().lower()

    if mode == "local":

        kubeconfig = Path(
            os.getenv(
                "MCP_KUBECONFIG",
                str(PROJECT_ROOT / ".local" / "mcp-kubeconfig.yaml")
            )
        )

        if not kubeconfig.is_file():
            raise RuntimeError(
                "Restricted MCP kubeconfig not found."
            )

        config.load_kube_config(
            config_file=str(kubeconfig),
            context="sre-mcp-local",
            persist_config=False
        )

        print(
            "Kubernetes authentication: restricted local kubeconfig",
            file=sys.stderr
        )

    elif mode == "incluster":

        config.load_incluster_config()

        print(
            "Kubernetes authentication: in-cluster ServiceAccount",
            file=sys.stderr
        )

    else:

        raise RuntimeError(
            f"Unsupported Kubernetes authentication mode: {mode}"
        )
