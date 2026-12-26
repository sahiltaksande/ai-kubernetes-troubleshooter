from kubernetes import client, config

config.load_kube_config(context="kind-kind")

v1 = client.CoreV1Api()

pods = v1.list_namespaced_pod(
    namespace="devsecops",
    _request_timeout=15
)

print("Successfully connected to Kubernetes")
print("-" * 70)

for pod in pods.items:
    print(
        f"Pod: {pod.metadata.name} | "
        f"Status: {pod.status.phase} | "
        f"Node: {pod.spec.node_name}"
    )
