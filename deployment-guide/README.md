# AWS Deployment Guide

Deploy the **AI-Powered Kubernetes Troubleshooting & Reliability Platform** on Amazon EKS, with a monitored microservices workload, centralized observability, an evidence-grounded AI agent and human-approved remediation.

[Back to project](../README.md) · [Architecture](../screenshots/00-architecture/architecture.png) · [Incident demo runbook](../docs/demo-runbook.txt)

> **Scope:** This guide reconstructs the project's demonstrated EKS deployment using the checked-in Terraform, Kubernetes and Helm configurations. It is intended for a fresh, dedicated learning environment. The original deployment and image-pull recovery were demonstrated on EKS; the portable commands below have not been independently rerun in a new AWS account. Stop at a failed verification step before continuing.

## Deployment at a glance

| Layer | Deployment |
|---|---|
| Infrastructure | Terraform, Amazon EKS, Amazon ECR, VPC, NAT Gateway |
| Compute | Two managed x86-64 EC2 worker nodes; scaling range 2–3 |
| AWS authorization | EKS Pod Identity for EBS CSI and AWS Load Balancer Controller |
| Workload | React frontend, three FastAPI microservices, PostgreSQL |
| Observability | Prometheus, Alertmanager, Grafana, Loki, Grafana Alloy |
| AI platform | FastAPI backend, custom Python agent, Gemini, MCP, RAG, Qdrant, PostgreSQL |
| AgentOps | OpenTelemetry, optional Langfuse |
| Networking | Gateway API and one IP-target Application Load Balancer; internal ClusterIP services |
| Storage | Encrypted gp3 EBS volumes, provisioned dynamically by EBS CSI |

**Deployment sequence:** AWS infrastructure → container images → namespaces, storage and RBAC → load balancer controller → lab workload → observability → databases and runbook indexing → backend and dashboard → Gateway API → validation and incident demo.

## 1. Prerequisites

Install and configure:

- AWS CLI v2 and an AWS identity authorized to provision the project's resources.
- Terraform 1.10 or later, Git, Docker with Linux containers and BuildKit.
- kubectl compatible with the selected EKS version, Helm, Python 3.12, Node.js and npm.
- A Gemini API key with access to the generation and embedding models configured in the project.
- Optionally, a Langfuse project and its API credentials for trace export.

The original deployment used Mumbai (`ap-south-1`), EKS `1.37`, and `m7i-flex.large` nodes. Confirm these are offered and available to your AWS account. EKS, EC2, NAT, ALB, public IPv4, EBS, ECR and API calls can incur charges; this is not a guaranteed free-tier deployment. Set an AWS budget and destroy resources after the demonstration.

Use project-scoped IAM permissions for EC2 networking, EKS and managed node groups/add-ons, ECR, IAM role and policy lifecycle, restricted `iam:PassRole`, Pod Identity associations and required service-linked roles. The provisioning identity must also be able to destroy these resources, including releasing and disassociating Elastic IPs. Have an AWS administrator grant missing permissions; do not attach broad administrator policies simply to bypass an error. Runtime workload roles are defined separately in Terraform and Kubernetes RBAC.

### Clone and prepare the repository

All commands are designed for Bash (including Git Bash on Windows). Run from the repository root unless indicated otherwise. Keep the same deployment terminal for shell variables; open separate terminals for port-forwards, using the same Kubernetes context. Use private terminals, not recorded or shared consoles, when handling credentials.

```bash
git clone https://github.com/sahiltaksande/ai-kubernetes-troubleshooter.git
cd ai-kubernetes-troubleshooter

aws --version
terraform version
kubectl version --client
helm version
docker info --format '{{.ServerVersion}}'
python --version
node --version
npm --version
```

```bash
export AWS_REGION=ap-south-1
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""
export K8S_CONTEXT=ai-sre-eks

aws sts get-caller-identity
aws eks describe-cluster-versions --region "$AWS_REGION" --query 'clusterVersions[?clusterVersion==`1.37`].[clusterVersion,status]' --output table
aws ec2 describe-instance-type-offerings --region "$AWS_REGION" --location-type availability-zone --filters Name=instance-type,Values=m7i-flex.large --query 'InstanceTypeOfferings[].Location'

export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export ECR_REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

mkdir -p .local
git check-ignore .env .local/ terraform/terraform.tfvars terraform/terraform.tfstate
```

If you use an AWS profile, export `AWS_PROFILE` before these commands and retain it for Terraform, kubectl authentication and all AWS operations.

> The Terraform resource names and repository names are fixed by the project configuration. Use a dedicated environment without conflicting IAM roles, ECR repositories or an existing cluster of the same name. If a supported equivalent Kubernetes version or instance type is required, adjust `terraform.tfvars` and validate add-on/chart compatibility.

## 2. Provision the AWS infrastructure

Find your current **public IPv4** address using a trusted IP lookup and enter it when prompted. Do not use your private LAN address or `0.0.0.0/0`.

```bash
read -r -p "Your current public IPv4: " PUBLIC_IP
export PUBLIC_CIDR="$PUBLIC_IP/32"
python -c 'import ipaddress, os; n=ipaddress.IPv4Network(os.environ["PUBLIC_CIDR"]); assert n.network_address.is_global; print(n)'
```

Proceed only if the validation succeeds.

```bash
cp terraform/terraform.tfvars.example terraform/terraform.tfvars

python - <<'PY'
from pathlib import Path
import os
p = Path("terraform/terraform.tfvars")
p.write_text(p.read_text().replace("203.0.113.10/32", os.environ["PUBLIC_CIDR"]))
PY

terraform -chdir=terraform init
terraform -chdir=terraform fmt -check
terraform -chdir=terraform validate
terraform -chdir=terraform plan -out=tfplan
```

Review the plan. If it matches the expected new resources, apply it:

```bash
terraform -chdir=terraform apply tfplan
terraform -chdir=terraform output

export CLUSTER_NAME=$(terraform -chdir=terraform output -raw cluster_name)
export VPC_ID=$(terraform -chdir=terraform output -raw vpc_id)
```

Terraform creates the VPC, two public and two private subnets across two availability zones, Internet Gateway, NAT Gateway, EIP, routing, the EKS control plane, managed worker nodes, IAM resources, six ECR repositories and the EKS add-ons. The cluster endpoint is accessible privately and from the authorized public CIDR. No OIDC-based IRSA is required by this configuration.

Connect to the cluster:

```bash
aws eks update-kubeconfig --region "$AWS_REGION" --name "$CLUSTER_NAME" --alias "$K8S_CONTEXT"

kubectl --context "$K8S_CONTEXT" get nodes -o wide
kubectl --context "$K8S_CONTEXT" get pods -n kube-system
aws eks list-addons --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION"
aws eks list-pod-identity-associations --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION"
```

**Checkpoint:** both workers should be Ready; the EBS CSI controller/node pods, Pod Identity agent, DNS and networking components should be running. Terraform also creates the AWS Load Balancer Controller IAM policy, role and Pod Identity association. The controller itself is installed later using Helm.

## 3. Build and publish container images

ECR repositories are immutable, scanned on push, and encrypted. Build x86-64 Linux images because the selected node type uses that architecture. Use a unique tag for each new image version; never overwrite an existing tag.

### 3.1 AI platform images

```bash
export PLATFORM_TAG="$(git rev-parse --short=12 HEAD)-$(date -u +%Y%m%d%H%M%S)"

aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$ECR_REGISTRY"

docker build --platform linux/amd64 -f backend/Dockerfile -t "$ECR_REGISTRY/ai-sre-backend:$PLATFORM_TAG" .
docker build --platform linux/amd64 -f dashboard/Dockerfile -t "$ECR_REGISTRY/ai-sre-dashboard:$PLATFORM_TAG" dashboard

docker run --rm "$ECR_REGISTRY/ai-sre-backend:$PLATFORM_TAG" python -m pip check

docker push "$ECR_REGISTRY/ai-sre-backend:$PLATFORM_TAG"
docker push "$ECR_REGISTRY/ai-sre-dashboard:$PLATFORM_TAG"
```

The backend image contains the FastAPI application, agent, MCP server, RAG pipeline, knowledge base and Alembic migrations. The dashboard image builds the React application and serves it through NGINX.

### 3.2 Lab microservices

The four workload images are built from the separate [microservices source repository](https://github.com/sahiltaksande/devsecops-platform), not from this troubleshooting repository. Clone it alongside the current project. The original deployment used source/image revision `fe6d0d7d863a`; use that revision when it is present and compatible.

```bash
git clone https://github.com/sahiltaksande/devsecops-platform.git ../devsecops-platform

(
  cd ../devsecops-platform || exit 1
  git cat-file -e 'fe6d0d7d863a^{commit}' && git checkout --detach fe6d0d7d863a
  git ls-files '*Dockerfile'
)
```

If the original revision is unavailable, select an accessible revision compatible with the checked-in cloud manifests and migration commands, then verify its Dockerfiles. Obtain a fresh tag:

```bash
export LAB_TAG="$(git -C ../devsecops-platform rev-parse --short=12 HEAD)-$(date -u +%Y%m%d%H%M%S)"
```

The following builds each service from the directory containing its Dockerfile. It requires exactly one matching Dockerfile per service; if the source layout or build context has changed, inspect its Dockerfile and adjust the build context explicitly.

```bash
(
  set -e
  cd ../devsecops-platform
  for service in user-service product-service order-service frontend; do
    mapfile -t matches < <(git ls-files | grep -E "(^|/)${service}/Dockerfile$")
    if [ "${#matches[@]}" -ne 1 ]; then
      echo "Locate the correct Dockerfile for $service before continuing."
      exit 1
    fi
    file="${matches[0]}"
    docker build --platform linux/amd64 -f "$file" -t "$ECR_REGISTRY/devsecops-$service:$LAB_TAG" "$(dirname "$file")"
    docker push "$ECR_REGISTRY/devsecops-$service:$LAB_TAG"
  done
)
```

Verify all six images were pushed:

```bash
for repo in ai-sre-backend ai-sre-dashboard devsecops-user-service devsecops-product-service devsecops-order-service devsecops-frontend; do
  case "$repo" in ai-sre-*) tag="$PLATFORM_TAG";; *) tag="$LAB_TAG";; esac
  aws ecr describe-images --region "$AWS_REGION" --repository-name "$repo" --image-ids imageTag="$tag" --query 'imageDetails[0].[repositoryName,imageTags,imageDigest]' --output table || break
done
```

## 4. Render account-specific Kubernetes configuration

The repository retains manifests from the original deployment. Do not deploy their original ECR registry, tags, VPC ID or documentation-only public IP unchanged.

Make a private working copy in the ignored `.local/` directory, then replace the image references, controller VPC and ALB source CIDR. This also keeps the backend migration Job on the same image version as the backend Deployment.

```bash
export RENDERED=.local/aws-deploy

python - <<'PY'
import os, re, shutil
from pathlib import Path

dst = Path(os.environ["RENDERED"])
if dst.exists():
    raise SystemExit("Working copy already exists. Move it aside before rendering a fresh deployment.")
shutil.copytree("kubernetes/cloud", dst)
registry = os.environ["ECR_REGISTRY"]
pattern = r'\d{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/(ai-sre-(?:backend|dashboard)|devsecops-(?:user-service|product-service|order-service|frontend)):[\w.-]+'
def replace_image(m):
    repo = m.group(1)
    tag = os.environ["PLATFORM_TAG"] if repo.startswith("ai-sre-") else os.environ["LAB_TAG"]
    return f"{registry}/{repo}:{tag}"
for path in dst.rglob("*.yaml"):
    text = re.sub(pattern, replace_image, path.read_text())
    if path.name == "alb-controller-values.yaml":
        text = re.sub(r"(?m)^vpcId:.*$", "vpcId: " + os.environ["VPC_ID"], text)
        text = re.sub(r"(?m)^clusterName:.*$", "clusterName: " + os.environ["CLUSTER_NAME"], text)
        text = re.sub(r"(?m)^region:.*$", "region: " + os.environ["AWS_REGION"], text)
    if path.name == "loadbalancer-config.yaml":
        text = text.replace("203.0.113.10/32", os.environ["PUBLIC_CIDR"])
    path.write_text(text)
print("Rendered:", dst)
PY

grep -R -nE 'image:|vpcId:|clusterName:|sourceRanges:' "$RENDERED"
cat "$RENDERED/gateway/loadbalancer-config.yaml"
```

Confirm every private image uses your ECR registry and the correct new tag. If the IP address changes later, update both the Terraform endpoint allowlist and rendered ALB config; do not open them to the world. The remaining service DNS names and namespaces are deliberately unchanged.

## 5. Configure namespaces, storage and Kubernetes permissions

```bash
kubectl --context "$K8S_CONTEXT" apply -f kubernetes/base/namespaces.yaml
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/storageclass.yaml"
kubectl --context "$K8S_CONTEXT" apply -f kubernetes/rbac/

kubectl --context "$K8S_CONTEXT" get namespaces
kubectl --context "$K8S_CONTEXT" get storageclass
kubectl --context "$K8S_CONTEXT" -n devsecops get role,rolebinding
```

| Namespace | Purpose |
|---|---|
| `devsecops` | Monitored microservices and incident simulations |
| `monitoring` | Metrics, logs, dashboards and alert delivery |
| `ai-sre` | Troubleshooting backend, frontend, incident database and vector store |

The encrypted gp3 StorageClass uses the EBS CSI provisioner and `WaitForFirstConsumer`. PVCs may remain Pending until their consuming Pods are scheduled. Its reclaim policy is Delete; deleting a PVC can delete the underlying volume.

The diagnostic ServiceAccount, `sre-mcp-reader`, can read selected workload resources in `devsecops`. The separate `sre-remediation-executor` can only get and patch the authorized test Deployment.

```bash
kubectl --context "$K8S_CONTEXT" auth can-i list pods -n devsecops --as=system:serviceaccount:ai-sre:sre-mcp-reader
kubectl --context "$K8S_CONTEXT" auth can-i patch deployments -n devsecops --as=system:serviceaccount:ai-sre:sre-mcp-reader

kubectl --context "$K8S_CONTEXT" auth can-i patch deployment/sre-test-imagepull -n devsecops --as=system:serviceaccount:ai-sre:sre-remediation-executor
kubectl --context "$K8S_CONTEXT" auth can-i patch deployment/user-service -n devsecops --as=system:serviceaccount:ai-sre:sre-remediation-executor
```

Expected results: `yes, no, yes, no`. An authorized cluster administrator is needed to perform impersonation checks.

## 6. Install AWS Load Balancer Controller and Gateway API CRDs

Use the chart versions from the demonstrated deployment. On a fresh cluster, the controller chart installs its AWS-specific CRDs; install the matching standard Gateway API CRDs first.

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update

kubectl --context "$K8S_CONTEXT" apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.6.0/standard-install.yaml

helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller \
  --kube-context "$K8S_CONTEXT" -n kube-system --version 3.8.0 \
  -f "$RENDERED/alb-controller-values.yaml" --wait --timeout 10m

kubectl --context "$K8S_CONTEXT" -n kube-system get deployment aws-load-balancer-controller
kubectl --context "$K8S_CONTEXT" get crd | grep -E 'gateway.networking.k8s.io|gateway.k8s.aws|targetgroupbindings'
```

If AWS Gateway extension CRDs are absent, install the CRDs from the matching controller chart, rather than an unrelated latest release:

```bash
helm show crds eks/aws-load-balancer-controller --version 3.8.0 > .local/lbc-crds.yaml
kubectl --context "$K8S_CONTEXT" apply --server-side -f .local/lbc-crds.yaml
```

**Checkpoint:** controller is 2/2 Ready, and Gateway, HTTPRoute, LoadBalancerConfiguration and TargetGroupConfiguration resources are recognized by kubectl.

The Pod Identity association grants the controller AWS API credentials for reconciliation. The controller will provision an ALB only once the Gateway resources are applied. No static AWS access keys need to be placed in controller Pods.

## 7. Deploy the monitored microservices

### 7.1 PostgreSQL

Generate a fresh strong database password. Avoid showing secret values or storing them in Git. The following uses the Python standard library and directly supplies the Secret manifest on stdin, without putting secret data in shell arguments or using a client-side last-applied annotation.

```bash
python - <<'PY'
import json, os, secrets, subprocess
secret = {
    "apiVersion": "v1", "kind": "Secret",
    "metadata": {"name": "postgres-secret", "namespace": "devsecops"},
    "type": "Opaque",
    "stringData": {"POSTGRES_USER": "postgres", "POSTGRES_PASSWORD": secrets.token_hex(32)}
}
subprocess.run(["kubectl", "--context", os.environ["K8S_CONTEXT"], "create", "-f", "-"],
               input=json.dumps(secret), text=True, check=True)
PY

kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/lab-workloads/postgres.yaml"
kubectl --context "$K8S_CONTEXT" -n devsecops rollout status statefulset/postgres --timeout=300s
kubectl --context "$K8S_CONTEXT" -n devsecops get pods,pvc
```

The default `devsecops` database is created during initial PostgreSQL startup. Create the other two databases on a fresh install:

```bash
kubectl --context "$K8S_CONTEXT" -n devsecops exec postgres-0 -- psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE product_db;"
kubectl --context "$K8S_CONTEXT" -n devsecops exec postgres-0 -- psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE order_db;"
```

If redeploying against existing database storage, skip database creation if the databases already exist. Do not replace the Secret of an initialized PostgreSQL database without coordinating password rotation.

### 7.2 Database migrations and applications

```bash
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/lab-workloads/migrations/"

for service in user-service product-service order-service; do
  kubectl --context "$K8S_CONTEXT" -n devsecops wait --for=condition=complete "job/$service-migration" --timeout=300s || break
done
kubectl --context "$K8S_CONTEXT" -n devsecops get jobs
```

Proceed only when all three Alembic Jobs are Complete.

```bash
for service in user-service product-service order-service frontend; do
  kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/lab-workloads/$service.yaml" || break
  kubectl --context "$K8S_CONTEXT" -n devsecops rollout status "deployment/$service" --timeout=300s || break
done

kubectl --context "$K8S_CONTEXT" -n devsecops get pods,svc,deploy
```

**Checkpoint:** all four Deployments and PostgreSQL are Ready, migrations are Complete, and PostgreSQL's 5 GiB PVC is Bound. The monitored application services remain internal; this guide does not install the separate project's Jenkins or Argo CD pipeline.

## 8. Deploy centralized observability

```bash
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --kube-context "$K8S_CONTEXT" -n monitoring --version 96.9.5 \
  -f observability/prometheus/values-cloud.yaml --wait --timeout 15m

helm upgrade --install loki grafana/loki \
  --kube-context "$K8S_CONTEXT" -n monitoring --version 7.8.0 \
  -f observability/loki/values-cloud.yaml --wait --timeout 15m

helm upgrade --install alloy grafana/alloy \
  --kube-context "$K8S_CONTEXT" -n monitoring --version 1.17.0 \
  -f observability/alloy/values-cloud.yaml --wait --timeout 10m

kubectl --context "$K8S_CONTEXT" -n monitoring get pods,svc,pvc
```

If a chart version is unavailable, inspect `helm search repo <chart> --versions` and choose a compatible version after reviewing its values and CRDs. Do not silently replace all pinned charts with latest releases.

- Prometheus scrapes metrics and evaluates incident rules.
- Alertmanager groups and forwards firing/resolved alerts to the AI platform.
- Alloy reads logs from the `devsecops` namespace and sends them to Loki.
- Grafana visualizes metrics and logs.
- Persistent storage is configured for Prometheus, Grafana and Loki; the stack uses a small, single-replica lab configuration.

The webhook is installed after the backend is ready. This avoids sending alerts before the receiver can process them.

## 9. Deploy the AI platform's databases and index runbooks

### 9.1 PostgreSQL and Qdrant

```bash
python - <<'PY'
import json, os, secrets, subprocess
secret = {
    "apiVersion": "v1", "kind": "Secret",
    "metadata": {"name": "sre-database-secret", "namespace": "ai-sre"},
    "type": "Opaque",
    "stringData": {
        "POSTGRES_DB": "sre_platform",
        "POSTGRES_USER": "sre_admin",
        "POSTGRES_PASSWORD": secrets.token_hex(32)
    }
}
subprocess.run(["kubectl", "--context", os.environ["K8S_CONTEXT"], "create", "-f", "-"],
               input=json.dumps(secret), text=True, check=True)
PY

kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/platform/postgres.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/platform/qdrant.yaml"

kubectl --context "$K8S_CONTEXT" -n ai-sre rollout status statefulset/sre-postgres --timeout=300s
kubectl --context "$K8S_CONTEXT" -n ai-sre rollout status statefulset/qdrant --timeout=300s
kubectl --context "$K8S_CONTEXT" -n ai-sre get pods,pvc
```

PostgreSQL stores incident, remediation and audit records. Qdrant v1.15.5 stores embedded runbook chunks. Their gp3 PVCs request 5 GiB and 2 GiB respectively. Neither service is exposed publicly.

### 9.2 Prepare credentials and index the knowledge base

Use the same model and dimensions for indexing and query embeddings. The committed configuration uses `gemini-embedding-2`, dimension `768`, and collection `sre_runbooks_v1`. If the model is unavailable to your API key, configure a supported model consistently in the indexer and backend and rebuild the collection.

In the deployment terminal, create a Python environment if one is not already present:

```bash
python -m venv .venv
# Windows Git Bash:
source .venv/Scripts/activate
# Linux/macOS: source .venv/bin/activate

python -m pip install -r rag/requirements.txt

read -r -s -p "Gemini API key: " GEMINI_API_KEY
echo
export GEMINI_API_KEY
```

In a **separate terminal**, start the Qdrant port-forward and keep it running:

```bash
kubectl --context ai-sre-eks -n ai-sre port-forward --address 127.0.0.1 svc/qdrant 6334:6333
```

Back in the deployment terminal:

```bash
EMBEDDING_MODEL_ID=gemini-embedding-2 \
EMBEDDING_DIMENSIONS=768 \
QDRANT_COLLECTION=sre_runbooks_v1 \
QDRANT_URL=http://127.0.0.1:6334 \
python -m rag.ingestion.index_cli

curl --fail --silent --show-error http://127.0.0.1:6334/collections/sre_runbooks_v1
```

**Checkpoint:** the collection should be green with 768-dimensional vectors and approximately 90 points for the original knowledge base. A small collection can use full scans even when `indexed_vectors_count` is zero. A changed knowledge base may produce a different point count. Stop the Qdrant port-forward once indexing and verification finish.

See [RAG implementation and retrieval evaluation](../rag/README.md) for the indexing and retrieval design.

## 10. Configure and deploy the FastAPI backend and dashboard

### 10.1 Select telemetry mode

The cloud ConfigMap enables OTLP tracing. To deploy without Langfuse, change the **rendered copy only** to disabled:

```bash
sed -i 's/TELEMETRY_MODE: otlp/TELEMETRY_MODE: disabled/' "$RENDERED/platform/backend-config.yaml"

export TELEMETRY_OTLP_ENDPOINT=""
export TELEMETRY_OTLP_HEADERS=""
```

For AgentOps traces, keep (or restore) `TELEMETRY_MODE: otlp`. Create a Langfuse project, then configure its regional OTLP HTTP trace endpoint (for example, `https://cloud.langfuse.com/api/public/otel/v1/traces`) and authorization headers using the format accepted by `agents/configuration/telemetry_settings.py` and `agents/observability/telemetry.py`. Check the [Langfuse OpenTelemetry configuration](https://langfuse.com/integrations/native/opentelemetry) for your endpoint and header requirements. Direct exporters may require the ingestion-version header in addition to Basic authentication.

```bash
# Optional — only if enabling OTLP:
sed -i 's/TELEMETRY_MODE: disabled/TELEMETRY_MODE: otlp/' "$RENDERED/platform/backend-config.yaml"
grep -nE 'headers|endpoint|OTLPSpanExporter' agents/configuration/telemetry_settings.py agents/observability/telemetry.py

read -r -p "OTLP trace endpoint: " TELEMETRY_OTLP_ENDPOINT
read -r -s -p "OTLP headers in the project's accepted format: " TELEMETRY_OTLP_HEADERS
echo
export TELEMETRY_OTLP_ENDPOINT TELEMETRY_OTLP_HEADERS
```

Do not run the optional block unless enabling OTLP. Evaluation judge and external score publishing remain disabled as in the cloud manifest. Investigation budgets remain 8 LLM requests, 12 tools, 20,000 total tokens and 180 seconds; these are limits, not targets or guarantees of report completion.

### 10.2 Backend credentials and secured alert delivery

Create the backend Secret and a separate monitoring Secret containing the same generated webhook credential. The webhook credential is also used by the lab dashboard's incident API; the approval credential protects remediation operations. They are independent of AWS credentials and Kubernetes ServiceAccount tokens.

```bash
python - <<'PY'
import json, os, secrets, subprocess
if not os.environ.get("GEMINI_API_KEY"):
    raise SystemExit("Set GEMINI_API_KEY first.")
def create(namespace, name, data):
    secret = {"apiVersion":"v1","kind":"Secret","metadata":{"name":name,"namespace":namespace},
              "type":"Opaque","stringData":data}
    subprocess.run(["kubectl","--context",os.environ["K8S_CONTEXT"],"create","-f","-"],
                   input=json.dumps(secret),text=True,check=True)

webhook = secrets.token_hex(32)
create("ai-sre","sre-backend-secret",{
    "GEMINI_API_KEY":os.environ["GEMINI_API_KEY"],
    "SRE_WEBHOOK_TOKEN":webhook,
    "SRE_APPROVAL_TOKEN":secrets.token_hex(32),
    "TELEMETRY_OTLP_ENDPOINT":os.environ.get("TELEMETRY_OTLP_ENDPOINT",""),
    "TELEMETRY_OTLP_HEADERS":os.environ.get("TELEMETRY_OTLP_HEADERS","")
})
create("monitoring","sre-webhook-auth",{"token":webhook})
PY

unset GEMINI_API_KEY TELEMETRY_OTLP_ENDPOINT TELEMETRY_OTLP_HEADERS
```

These creation commands are for a clean deployment. If a Secret already exists, investigate before changing it; do not regenerate the webhook on one side without updating the other. Kubernetes Secrets are not a replacement for production-grade secret management.

### 10.3 Remediation authentication

The backend uses in-cluster Kubernetes authentication for MCP diagnostics, with the Pod's projected, rotating ServiceAccount credentials. The existing remediation implementation expects a separate kubeconfig with context `sre-remediation-local`. For this lab deployment, create it with a short-lived, scoped ServiceAccount token. It is mounted read-only inside the backend; it is not an administrator kubeconfig.

```bash
python - <<'PY'
import json, os, subprocess
ctx = os.environ["K8S_CONTEXT"]
def run(*args):
    return subprocess.check_output(["kubectl","--context",ctx,*args],text=True).strip()
ca = json.loads(run("config","view","--minify","--flatten","--raw","-o","json"))["clusters"][0]["cluster"]["certificate-authority-data"]
token = run("-n","ai-sre","create","token","sre-remediation-executor","--duration=2h")
kubeconfig = {
    "apiVersion":"v1","kind":"Config",
    "clusters":[{"name":"eks","cluster":{"server":"https://kubernetes.default.svc","certificate-authority-data":ca}}],
    "users":[{"name":"executor","user":{"token":token}}],
    "contexts":[{"name":"sre-remediation-local","context":{"cluster":"eks","user":"executor","namespace":"devsecops"}}],
    "current-context":"sre-remediation-local"
}
secret = {"apiVersion":"v1","kind":"Secret",
          "metadata":{"name":"sre-remediation-auth","namespace":"ai-sre"},
          "type":"Opaque","stringData":{"kubeconfig.yaml":json.dumps(kubeconfig)}}
subprocess.run(["kubectl","--context",ctx,"create","-f","-"],
               input=json.dumps(secret),text=True,check=True)
PY
```

Keep `SRE_REMEDIATION_ENABLED=false` for normal operation. The requested token duration is subject to the API server's limits. It does not rotate automatically inside this kubeconfig. For a later demo, renew it by rerunning the Python block with the final `create` changed to `replace` (only for the existing `sre-remediation-auth` Secret); then restart the backend and verify rollout. Do not delete the Secret while the Deployment needs it.

**Security boundary:** AWS Pod Identity supplies AWS credentials for the infrastructure controllers; Kubernetes RBAC supplies Kubernetes permissions for these two AI-platform identities. The current lab mounts both diagnostic and remediation credentials in the same backend Pod, so it is not strong process isolation. A production design should separate execution into a dedicated workload with its own rotating identity and stronger approval authentication.

### 10.4 Run backend database migrations

```bash
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/platform/backend-config.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/platform/backend-migration.yaml"

kubectl --context "$K8S_CONTEXT" -n ai-sre wait --for=condition=complete job/sre-backend-migration --timeout=300s
kubectl --context "$K8S_CONTEXT" -n ai-sre logs job/sre-backend-migration
```

### 10.5 Start the platform

```bash
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/platform/backend.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/platform/dashboard.yaml"

kubectl --context "$K8S_CONTEXT" -n ai-sre rollout status deployment/sre-backend --timeout=300s
kubectl --context "$K8S_CONTEXT" -n ai-sre rollout status deployment/sre-dashboard --timeout=300s

kubectl --context "$K8S_CONTEXT" -n ai-sre get pods,svc,jobs,pvc
kubectl --context "$K8S_CONTEXT" -n ai-sre exec deployment/sre-backend -- python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"
```

Expected health response: `{"status":"healthy","service":"ai-sre-backend","database":"connected"}`.

Validate the MCP subprocess can initialize using the in-cluster credentials:

```bash
kubectl --context "$K8S_CONTEXT" -n ai-sre exec -i deployment/sre-backend -- python - <<'PY'
import asyncio
from agents.mcp_client import MCPClient, build_server_environment
async def main():
    env = build_server_environment()
    assert env.get("KUBERNETES_SERVICE_HOST") and env.get("KUBERNETES_SERVICE_PORT")
    async with MCPClient.connect() as mcp:
        print("MCP connected:", len(mcp.tools), "tools")
asyncio.run(main())
PY
```

Expected: 16 tools in the original implementation. This is a connection/initialization check, not an end-to-end test of all tool calls. The historical cloud fix added both Kubernetes service environment variables to the MCP subprocess allowlist; do not use an earlier backend build without that fix.

## 11. Connect Prometheus alerts to the backend

```bash
kubectl --context "$K8S_CONTEXT" apply -f observability/alerting/alertmanager-config-cloud.yaml
kubectl --context "$K8S_CONTEXT" apply -f observability/alerting/prometheus-rules.yaml

kubectl --context "$K8S_CONTEXT" -n monitoring get alertmanagerconfig,prometheusrule
kubectl --context "$K8S_CONTEXT" -n monitoring get pods
```

The custom rules monitor the workload namespace. Alertmanager matches `SRE.*` alerts in `devsecops`, groups by alert name, namespace and pod, and delivers firing and resolved events to:

```text
http://sre-backend.ai-sre.svc.cluster.local:8000/webhooks/alertmanager
```

The receiver uses Bearer authorization loaded from `sre-webhook-auth`. The backend accepts the event, persists the incident, orchestrates the MCP/RAG/Gemini investigation and exposes its status and evidence to the dashboard.

### Check metrics and rules

In separate terminals:

```bash
kubectl --context ai-sre-eks -n monitoring port-forward --address 127.0.0.1 svc/monitoring-kube-prometheus-prometheus 9090:9090
```

```bash
kubectl --context ai-sre-eks -n monitoring port-forward --address 127.0.0.1 svc/monitoring-kube-prometheus-alertmanager 9093:9093
```

Open http://127.0.0.1:9090/rules and http://127.0.0.1:9093/ to inspect the rules and alerts. The project configures nine incident alert rules; an active condition must persist for the configured duration before firing.

### Optional: Grafana

```bash
kubectl --context ai-sre-eks -n monitoring port-forward --address 127.0.0.1 svc/monitoring-grafana 3000:80
```

Open http://127.0.0.1:3000/. Obtain the Grafana admin credentials from the release's Kubernetes Secret using a private terminal (check the Secret name with `kubectl --context ai-sre-eks -n monitoring get secrets`). The Prometheus datasource is supplied by the stack. To view application logs, add Loki as a datasource using `http://loki.monitoring.svc.cluster.local:3100` and query `{namespace="devsecops"}` in Explore.

## 12. Provision the Application Load Balancer

```bash
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/gateway/gatewayclass.yaml"
kubectl --context "$K8S_CONTEXT" wait --for=condition=Accepted gatewayclass/aws-alb --timeout=180s

kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/gateway/loadbalancer-config.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/gateway/targetgroups.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/gateway/gateway.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/gateway/dashboard-route.yaml"
kubectl --context "$K8S_CONTEXT" apply -f "$RENDERED/gateway/backend-route.yaml"

kubectl --context "$K8S_CONTEXT" -n ai-sre wait --for=condition=Programmed gateway/sre-gateway --timeout=600s
kubectl --context "$K8S_CONTEXT" -n ai-sre get gateway,httproute
kubectl --context "$K8S_CONTEXT" -n ai-sre describe httproute sre-backend-route

export ALB_DNS=$(kubectl --context "$K8S_CONTEXT" -n ai-sre get gateway sre-gateway -o jsonpath='{.status.addresses[0].value}')
echo "$ALB_DNS"
```

Allow time for ALB provisioning and target health checks:

```bash
aws elbv2 describe-load-balancers --region "$AWS_REGION" --names ai-sre-platform-alb --query 'LoadBalancers[0].[DNSName,State.Code]' --output table

curl --fail --show-error -I "http://$ALB_DNS/"
curl --fail --show-error "http://$ALB_DNS/api/health"
```

The ALB is internet-facing but restricted to the authorized /32, uses IP targets, and checks `/healthz` on the dashboard and `/health` on the backend.

| Path | Destination |
|---|---|
| `/` | Dashboard Service, port 80 |
| Exact `/api/health` | Backend Service, port 8000; rewritten to `/health` |

**Important:** The shipped Gateway does not publicly route the protected API or incoming Alertmanager webhooks. The ALB uses HTTP for the lab's static dashboard and health demonstration, not authenticated incident operations. Do not enter tokens on this HTTP listener. Production exposure would require TLS, identity-aware authentication and a carefully secured API routing configuration.

## 13. Open the authenticated dashboard

Use the existing Vite development proxy to access the EKS backend securely through a local Kubernetes port-forward. This avoids adding public routes for sensitive API operations. Stop any locally running FastAPI process on port 8000 first.

**Terminal A — backend port-forward (keep running):**

```bash
kubectl --context ai-sre-eks -n ai-sre port-forward --address 127.0.0.1 svc/sre-backend 8000:8000
```

**Terminal B — dashboard:**

```bash
cd dashboard
npm ci
npm run dev
```

Open the local URL printed by Vite (usually http://localhost:5173 or the next available port). The project proxies `/api` to the backend on port 8000. If a previous Vite process already owns the dev-server port, reuse or stop it.

Retrieve only the credentials you need from a trusted private terminal:

```bash
# Incident/dashboard token:
kubectl --context ai-sre-eks -n ai-sre get secret sre-backend-secret -o jsonpath='{.data.SRE_WEBHOOK_TOKEN}' | base64 -d; echo

# Remediation approval token, for authorized operators only:
kubectl --context ai-sre-eks -n ai-sre get secret sre-backend-secret -o jsonpath='{.data.SRE_APPROVAL_TOKEN}' | base64 -d; echo
```

Enter the requested token in the dashboard. Do not paste credentials into screenshots, Git, shell history or shared messages. The lab uses shared static tokens, not individual user accounts or a production RBAC-based approval system.

## 14. Run an incident and remediation demonstration

The original EKS demo validated image pull failure, diagnostic evidence, restricted remediation and deterministic recovery. The other incident manifests and nine configured alert rules are available for additional testing; they were not all independently validated end-to-end on EKS.

### 14.1 Trigger an image pull failure

From the repository root, with the backend and monitoring running:

```bash
kubectl --context ai-sre-eks apply -f kubernetes/incident-simulations/image-pull-failure.yaml
kubectl --context ai-sre-eks -n devsecops get pods -w
```

Wait for the test Pod to enter `ErrImagePull` / `ImagePullBackOff`, then stop the watch with Ctrl+C. Wait for the rule duration and Alertmanager grouping interval. Observe the alert in Prometheus/Alertmanager, and then inspect the incoming incident in the dashboard.

```bash
kubectl --context ai-sre-eks -n ai-sre logs deployment/sre-backend --tail=100
```

Look for a successful `POST /webhooks/alertmanager` (HTTP 202). In the dashboard, inspect the root cause, Kubernetes events, metrics/logs, retrieved runbooks and recommended corrective action. AgentOps records requests, tool calls, token usage, retrieval and investigation timing, and estimated LLM costs where available. If Langfuse is configured, use the trace ID to inspect the investigation spans.

### 14.2 Optional human-approved corrective action

Ensure the short-lived remediation token from Step 10.3 is still valid, and renew it if necessary. Explicitly enable the executor for this authorized laboratory workload only:

```bash
kubectl --context ai-sre-eks -n ai-sre patch configmap sre-backend-config --type merge -p '{"data":{"SRE_REMEDIATION_ENABLED":"true"}}'
kubectl --context ai-sre-eks -n ai-sre rollout restart deployment/sre-backend
kubectl --context ai-sre-eks -n ai-sre rollout status deployment/sre-backend --timeout=300s
```

Restart the backend port-forward if the old connection closed.

1. In the Remediation page, select the firing image-pull incident.
2. Create a remediation proposal for the authorized Deployment `sre-test-imagepull`.
3. Review the proposed action and approved replacement image, `nginx:alpine`.
4. Approve the request using the approval credential, then execute the authorized action through the dashboard.
5. Verify the rollout and wait for Prometheus/Alertmanager to report the resolved alert.
6. Open Recovery and request verification for the executed remediation.

```bash
kubectl --context ai-sre-eks -n devsecops rollout status deployment/sre-test-imagepull --timeout=180s
kubectl --context ai-sre-eks -n devsecops get pods
```

Recovery verification is deterministic: it checks deployment generation, expected image, desired/ready/updated/available replicas, removal of old replicas and the resolved alert status. A healthy deployment may show partial recovery until the linked alert is cleared. Investigation outcome (for example, incomplete due to a provider or report-generation problem) is distinct from the alert's resolved state.

Disable execution after testing:

```bash
kubectl --context ai-sre-eks -n ai-sre patch configmap sre-backend-config --type merge -p '{"data":{"SRE_REMEDIATION_ENABLED":"false"}}'
kubectl --context ai-sre-eks -n ai-sre rollout restart deployment/sre-backend
kubectl --context ai-sre-eks -n ai-sre rollout status deployment/sre-backend --timeout=300s

kubectl --context ai-sre-eks delete -f kubernetes/incident-simulations/image-pull-failure.yaml
```

The remediation policy and Kubernetes Role do not authorize edits to arbitrary microservices. For other problems, the agent provides evidence and recommendations; an operator can correct the source configuration, preferably via GitOps when that system manages the workload.

See [the demo runbook](../docs/demo-runbook.txt) for additional local incident scenarios. Always target the intended EKS context when adapting local commands.

## 15. Troubleshooting checkpoints

| Symptom | What to check |
|---|---|
| Terraform AccessDenied | Caller identity, project-scoped provisioning permissions and IAM restrictions. Never remove resources from Terraform state merely to bypass an error. |
| EKS API unreachable | Explicit kubeconfig context, AWS session and configured public endpoint CIDR; update it if your public IP changed. |
| ECR ImagePullBackOff | Rendered registry and image tag, node ECR permission, image architecture, NAT/egress and existence of pushed images. |
| PVC Pending | Consumer scheduling, gp3 StorageClass, EBS CSI/Pod Identity and Pod events. |
| Migration Job fails | Job logs, DB readiness, matching Secret credentials and database names; complete migrations before API rollout. |
| No incident generated | Prometheus rule and labels, Alertmanager matching and webhook token, backend service/health and logs. |
| MCP ConnectionClosedError | Backend subprocess allowlist includes `KUBERNETES_SERVICE_HOST` and `KUBERNETES_SERVICE_PORT`; in-cluster SA token is mounted; RBAC is correct. |
| RAG unavailable | Qdrant collection, matching embedding model/dimension, Gemini key and provider quota, backend service DNS. |
| Investigation incomplete | Inspect stop reason, trace, provider health, report validation and investigation budgets. An incomplete investigation can still contain useful evidence. |
| ALB not programmed or 503 | GatewayClass/HTTPRoute conditions, controller logs, IAM association, subnet discovery, target health and source CIDR. |
| Remediation rejected | Execution toggle, approval token, policy allowlist, scoped RBAC, expiry of the temporary remediation token. |
| Dashboard API unauthorized | Use local port-forward and Vite proxy, enter the correct incident/approval token. The public ALB routes only the static dashboard and health endpoint. |

Useful commands:

```bash
kubectl --context ai-sre-eks get pods -A
kubectl --context ai-sre-eks get pvc -A
kubectl --context ai-sre-eks get events -A --sort-by=.lastTimestamp
kubectl --context ai-sre-eks -n kube-system logs deployment/aws-load-balancer-controller --tail=80
kubectl --context ai-sre-eks describe nodes
```

## 16. Destroy the AWS environment

**Warning:** This section permanently removes the lab workloads, their persistent data, the deployed container images and the AWS infrastructure. Back up any incident records, runbooks/vector data, artifacts or screenshots you want to retain before continuing. Do not run against a shared cluster or shared ECR repositories. The source repository and Git history are not deleted.

Stop any local port-forwards and the Vite process. In the original deployment terminal (or re-export the variables from Steps 1–2), verify the AWS account, cluster and Terraform state first:

```bash
aws sts get-caller-identity
terraform -chdir=terraform state list
kubectl --context ai-sre-eks get namespaces
```

### 16.1 Delete the Gateway before its controller

```bash
kubectl --context ai-sre-eks -n ai-sre delete httproute sre-backend-route sre-dashboard-route --ignore-not-found
kubectl --context ai-sre-eks -n ai-sre delete gateway sre-gateway --ignore-not-found --timeout=300s

aws elbv2 describe-load-balancers --region "$AWS_REGION" --query "LoadBalancers[?LoadBalancerName=='ai-sre-platform-alb'].[LoadBalancerName,State.Code]" --output table
aws elbv2 describe-target-groups --region "$AWS_REGION" --query "TargetGroups[?VpcId=='$VPC_ID'].[TargetGroupName,VpcId]" --output table
```

Wait until the project's ALB and target groups are gone before continuing. Keep the controller and its IAM permissions intact during this reconciliation.

### 16.2 Remove monitoring and application workloads

```bash
helm uninstall alloy --kube-context ai-sre-eks -n monitoring
helm uninstall loki --kube-context ai-sre-eks -n monitoring

kubectl --context ai-sre-eks delete -f observability/alerting/alertmanager-config-cloud.yaml --ignore-not-found
kubectl --context ai-sre-eks delete -f observability/alerting/prometheus-rules.yaml --ignore-not-found

# Delete monitoring custom resources while their operator is still running.
kubectl --context ai-sre-eks -n monitoring delete prometheus monitoring-kube-prometheus-prometheus --ignore-not-found --timeout=300s
kubectl --context ai-sre-eks -n monitoring delete alertmanager monitoring-kube-prometheus-alertmanager --ignore-not-found --timeout=300s

helm uninstall monitoring --kube-context ai-sre-eks -n monitoring

kubectl --context ai-sre-eks delete namespace ai-sre devsecops monitoring --wait=true --timeout=300s
kubectl --context ai-sre-eks get namespaces
kubectl --context ai-sre-eks get pv
```

If the original operator is already removed and the monitoring namespace is stuck in Terminating, inspect `kubectl --context ai-sre-eks describe namespace monitoring`. In the original teardown, the only remaining objects were a Prometheus and an Alertmanager with the finalizer `monitoring.coreos.com/status-cleanup`. After verifying the workloads, PVCs, PVs and external resources are gone, a cluster administrator can resolve that specific finalizer on those remaining objects. Do not force-finalize the entire namespace or blindly remove unrelated finalizers.

Verify that dynamically provisioned volumes have been deleted before removing EBS CSI. Keep the EKS-managed 30 GiB node root volumes until Terraform removes the node group.

```bash
aws ec2 describe-volumes --region "$AWS_REGION" --query 'Volumes[].{ID:VolumeId,Size:Size,State:State,Name:Tags[?Key==`Name`]|[0].Value}' --output table
helm uninstall aws-load-balancer-controller --kube-context ai-sre-eks -n kube-system
```

### 16.3 Empty the six project ECR repositories

The Terraform ECR resources deliberately set `force_delete = false`, so images must be removed first. Only proceed after reviewing the repositories and ensuring none are used elsewhere. The following deletes tagged and untagged image manifests in the six repositories owned by this project.

```bash
aws ecr describe-repositories --region "$AWS_REGION" --query 'repositories[].repositoryName' --output table
read -r -p "Type DELETE-PROJECT-IMAGES to empty all six project ECR repos: " CONFIRM
export CONFIRM

python - <<'PY'
import json, os, subprocess, time
if os.environ.get("CONFIRM") != "DELETE-PROJECT-IMAGES":
    raise SystemExit("Cancelled.")
region = os.environ["AWS_REGION"]
repos = ["ai-sre-backend","ai-sre-dashboard",
         "devsecops-user-service","devsecops-product-service",
         "devsecops-order-service","devsecops-frontend"]
def aws(*args):
    return json.loads(subprocess.check_output(["aws","ecr",*args,"--region",region,"--output","json"],text=True))
for repo in repos:
    # Repeat to allow deletion of image indexes before their referenced manifests.
    for attempt in range(5):
        images = aws("list-images","--repository-name",repo).get("imageIds",[])
        digests = sorted({x["imageDigest"] for x in images})
        if not digests:
            print(repo, "empty")
            break
        for i in range(0,len(digests),100):
            batch = [{"imageDigest": d} for d in digests[i:i+100]]
            result = aws("batch-delete-image","--repository-name",repo,"--image-ids",json.dumps(batch))
            unexpected = [f for f in result.get("failures",[]) if f.get("failureCode") not in {"ImageReferencedByManifestList","ImageNotFound"}]
            if unexpected:
                raise SystemExit(f"{repo}: {unexpected}")
        time.sleep(2)
    else:
        if aws("list-images","--repository-name",repo).get("imageIds"):
            raise SystemExit(f"{repo}: images remain; inspect before destroying.")
        print(repo, "empty")
PY
unset CONFIRM
```

### 16.4 Destroy Terraform-managed resources

```bash
terraform -chdir=terraform plan -destroy -out=destroy.tfplan
```

Review the destructive plan and confirm that all resources belong to the dedicated lab. Then:

```bash
terraform -chdir=terraform apply destroy.tfplan
terraform -chdir=terraform state list
```

If Elastic IP destruction temporarily fails during NAT Gateway deletion, inspect its state and permissions, then retry a freshly generated destroy plan. The original deployment's EIP cleanup succeeded on retry after the NAT Gateway was removed. Do not discard Terraform state until destruction is verified.

### 16.5 Verify no billable lab resources remain

```bash
aws eks list-clusters --region "$AWS_REGION"
aws ec2 describe-instances --region "$AWS_REGION" --filters Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId'
aws ec2 describe-volumes --region "$AWS_REGION" --query 'Volumes[].VolumeId'
aws ec2 describe-addresses --region "$AWS_REGION" --query 'Addresses[].AllocationId'
aws ec2 describe-nat-gateways --region "$AWS_REGION" --filter Name=state,Values=pending,available,deleting --query 'NatGateways[].NatGatewayId'
aws elbv2 describe-load-balancers --region "$AWS_REGION" --query 'LoadBalancers[].LoadBalancerName'
aws ecr describe-repositories --region "$AWS_REGION" --query 'repositories[].repositoryName'
```

In a dedicated, otherwise empty account/region, the above resource lists should be empty. In a shared account, unrelated resources may remain; never delete those. Review AWS Billing/Cost Explorer for remaining charges, including usage outside this region. Optionally remove the now-stale local kubeconfig context with `kubectl config delete-context ai-sre-eks`. Log out of the ECR registry with `docker logout "$ECR_REGISTRY"`.

## Operational notes

This is a practical, cost-conscious learning deployment rather than a highly available production service. The backend uses one replica, in-process investigation execution, static dashboard tokens and a tightly scoped lab remediation policy. PostgreSQL, Qdrant and Loki use single-replica persistent storage. A production rollout should add durable queueing, workload identity isolation, TLS and authenticated access, managed secret rotation, network policies, HA data services/backups, tested upgrades and broader incident/remediation validation.

### References

- [Amazon EKS — install the AWS Load Balancer Controller with Helm](https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html)
- [AWS Load Balancer Controller v3.8 — Gateway API](https://kubernetes-sigs.github.io/aws-load-balancer-controller/v3.8/guide/gateway/gateway/)
- [Langfuse — OpenTelemetry integration](https://langfuse.com/integrations/native/opentelemetry)
- [Project AgentOps design](../docs/agent-observability.md) and [RAG integration](../docs/agent-rag-integration.md)
