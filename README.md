# AI-Powered Kubernetes Troubleshooting & Reliability Platform

**Evidence-driven Kubernetes incident investigation, human-approved remediation, and AI agent observability.**

![AWS EKS](https://img.shields.io/badge/Amazon%20EKS-FF9900?style=flat-square&logo=amazoneks&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?style=flat-square&logo=terraform&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-4285F4?style=flat-square&logo=googlegemini&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-20232A?style=flat-square)
![RAG](https://img.shields.io/badge/RAG-0D9488?style=flat-square)

[Architecture](#architecture) · [Incident workflow](#incident-workflow) · [Evaluation](#evaluation-and-cost-optimization) · [AWS deployment](deployment-guide/README.md) · [Demo runbook](docs/demo-runbook.txt)

## Overview

Monitoring systems tell engineers **what is failing**; identifying why it is failing and deciding how to recover still requires cross-checking events, logs, metrics and operational runbooks.

This project extends my previous [End-to-End CI/CD & GitOps Pipeline on Amazon EKS](https://github.com/sahiltaksande/devsecops-platform), which automated microservices delivery using Jenkins, Docker, Amazon ECR, Terraform and Argo CD. While the first project focused on application delivery, this project addresses post-deployment reliability through centralized observability, AI-powered incident investigation and human-approved remediation.

The platform reuses those microservices in a separate EKS lab environment. It turns Prometheus alerts into structured investigations, collects live Kubernetes evidence through MCP, retrieves relevant knowledge through RAG, and uses Gemini to generate grounded diagnostic recommendations.

A React dashboard brings incidents, evidence, remediation approvals, recovery checks and agent performance into a single workspace. Tested locally on kind and deployed on Amazon EKS using Terraform.

## Architecture

![AI-Powered Kubernetes SRE Architecture](screenshots/00-architecture/architecture.png)

[Editable architecture diagram](screenshots/00-architecture/architecture.drawio)

The EKS cluster contains three functional namespaces: `devsecops` (monitored microservices), `monitoring` (observability stack) and `ai-sre` (the troubleshooting platform). Gemini and Langfuse are external services. Incident records and the runbook vector index are stored in-cluster; selected diagnostic context is sent to the model for reasoning.

## Platform dashboard

![SRE Command Center](screenshots/01-dashboard/overview.png)

## Incident workflow

| Stage | Responsibility |
|---|---|
| **Detect** | Prometheus scrapes metrics and evaluates nine configured incident rules; Alloy forwards workload logs to Loki. |
| **Trigger** | Alertmanager groups firing/resolved alerts and sends an authenticated webhook to FastAPI. |
| **Investigate** | The Python agent retrieves operational runbooks using RAG and uses Gemini function calling to select MCP diagnostic tools. |
| **Diagnose** | The agent combines Kubernetes events, logs, metrics and runbook context into a structured, evidence-backed report with recommended actions. |
| **Approve & act** | An operator reviews the report and explicitly approves an allowlisted remediation request. A restricted executor performs the authorized Kubernetes operation. |
| **Verify** | Deterministic recovery checks compare deployment state, expected image, replica health, generation and alert resolution. |

### Supported incident scenarios

| Failure category | Typical evidence investigated |
|---|---|
| ImagePullBackOff / ErrImagePull | Image references, container state, pull errors and Pod events |
| CrashLoopBackOff | Container termination reason, exit codes, restart history and logs |
| OOMKilled | Container termination reason, memory configuration and utilization |
| CPU saturation / throttling | CPU usage, throttling metrics and resource limits |
| Pod scheduling failure | Pending Pods and scheduling events |
| Readiness probe failure | Container readiness, probe configuration, events and logs |
| Deployment unavailability | Desired, ready and available replicas and related Pod failures |

Nine alert rules cover these seven incident categories. Root causes are investigated dynamically, not hardcoded into the alert rules. The image-pull remediation path was demonstrated end-to-end on EKS; the other scenarios are diagnostic use cases, not independently verified automated recovery paths.

## Agent engineering

| Component | Implementation |
|---|---|
| **Custom agent orchestration** | Python, native Gemini function calling, structured outputs and report validation; no agent framework dependency. |
| **Model Context Protocol (MCP)** | 16 allowlisted diagnostic tools for Kubernetes resources, events, logs and observability data. Tool arguments and returned evidence are validated and sensitive values are redacted. |
| **Retrieval-augmented generation (RAG)** | 10 operational runbooks, 90 section-aware chunks, Gemini embeddings (768 dimensions), Qdrant cosine similarity and metadata filtering. |
| **Cost and context controls** | Bounded investigation requests, evidence projection, context deduplication, selective tool expansion, incremental indexing and explicit usage accounting. |
| **AgentOps** | OpenTelemetry instrumentation, Langfuse traces, latency breakdowns, token usage, estimated LLM costs and investigation stop reasons. |
| **Evaluation** | Deterministic and grounding checks, safety evaluation, retrieval benchmarks, and optional LLM-as-judge evaluation. |

Default investigation budgets: **8 LLM requests · 12 MCP tool calls · 20,000 tokens · 180 seconds**. These limits bound execution; they do not guarantee a completed diagnosis.

[Agent design and optimization](docs/agent-optimization-summary.md) · [RAG design](rag/README.md) · [Agent observability](docs/agent-observability.md)

### Investigation and recovery

<table>
  <tr>
    <td width="50%"><strong>Root-cause analysis</strong></td>
    <td width="50%"><strong>Recovery verification</strong></td>
  </tr>
  <tr>
    <td><a href="screenshots/02-incident-investigation/root-cause-analysis.png"><img src="screenshots/02-incident-investigation/root-cause-analysis.png" alt="Root-cause analysis"></a></td>
    <td><a href="screenshots/04-recovery/recovery-verification.png"><img src="screenshots/04-recovery/recovery-verification.png" alt="Recovery verification"></a></td>
  </tr>
</table>

[Live evidence and runbook citations](screenshots/02-incident-investigation/evidence-and-rag.png) · [AI recommendations](screenshots/02-incident-investigation/ai-recommendations.png) · [Remediation and audit trail](screenshots/03-remediation/remediation-audit.png)

## Evaluation and cost optimization

The platform evaluates retrieval quality separately from agent behavior, and records usage and costs instead of relying only on subjective response quality.

### RAG retrieval benchmark

| Metric | Validation result |
|---|---:|
| Top-1 retrieval accuracy | 100% |
| Precision@K | 92.86% |
| Recall@K | 69.44% |
| Mean reciprocal rank | 1.00 |
| Out-of-domain rejection | 100% |
| Average candidate retrieval latency | 1.90 s |

Validation dataset: **15 queries** (10 in-domain and 5 out-of-domain), following optimization on 30 development queries. Selected configuration: Top-K = 7, similarity threshold = 0.60.

### MCP-only vs. MCP + RAG

| Metric | MCP only | MCP + RAG |
|---|---:|---:|
| Total tokens | 48,713 | 41,222 |
| LLM requests | 13 | 10 |
| MCP tool calls | 16 | 13 |
| Estimated LLM cost | $0.0228573 | $0.0193824 |
| Applicable checks passed | 54/54 | 52/54 |
| Completed scenarios | 2/3 | 1/3 |
| Total elapsed time | 42.92 s | 47.06 s |

**15.38% observed token reduction · 15.20% estimated LLM cost reduction**

These are historical development measurements from three paired scenarios. Cost estimates exclude embeddings and are not provider billing totals. The RAG variant used fewer tokens and requests but had fewer completed scenarios and greater total latency. Retrieval accuracy and check pass rate are not equivalent to end-to-end diagnostic accuracy.

<details>
<summary><strong>View evaluation dashboard</strong></summary>

![Agent evaluation and optimization benchmark](screenshots/06-evaluation/evaluation-overview.png)

![RAG retrieval evaluation](screenshots/06-evaluation/rag-retrieval-evaluation.png)

</details>

[Evaluation methodology](docs/agent-evaluation.md) · [Cost accounting](docs/agent-cost-accounting.md)

## Agent observability

<table>
  <tr>
    <td width="50%"><strong>AgentOps</strong></td>
    <td width="50%"><strong>Langfuse tracing</strong></td>
  </tr>
  <tr>
    <td><a href="screenshots/05-agentops/agentops-overview.png"><img src="screenshots/05-agentops/agentops-overview.png" alt="AgentOps dashboard"></a></td>
    <td><a href="screenshots/07-langfuse/langfuse-investigation.png"><img src="screenshots/07-langfuse/langfuse-investigation.png" alt="Langfuse investigation trace"></a></td>
  </tr>
</table>

OpenTelemetry instruments embedding, retrieval, LLM generation and MCP tool execution. Langfuse visualizes correlated investigation traces, while the React dashboard aggregates persisted per-incident metrics, including failed or incomplete investigations.

[Per-investigation metrics](screenshots/05-agentops/agentops-metrics.png) · [EKS traces](screenshots/07-langfuse/langfuse-eks-traces.png) · [LLM generation](screenshots/07-langfuse/langfuse-generation.png)

## Security and infrastructure

- **AWS:** Terraform provisions an EKS managed node group spanning two AZs, a VPC with public/private subnets, NAT Gateway and ECR repositories. EKS Pod Identity grants AWS permissions to EBS CSI and the AWS Load Balancer Controller.
- **Networking and storage:** Gateway API configures an IP-target ALB with a restricted source CIDR; internal services stay private. PostgreSQL and Qdrant use encrypted gp3 persistent volumes.
- **Least privilege:** Namespace-scoped, read-only MCP ServiceAccount; separate remediation ServiceAccount restricted to one laboratory Deployment.
- **Controlled execution:** Human approval, policy allowlists and an execution toggle. The executor is not allowed to modify arbitrary microservices.
- **Credentials:** Authenticated Alertmanager webhook, separate approval token, Kubernetes Secrets and no committed cloud/API credentials. Sensitive dashboard operations use a local port-forward.

The EKS demonstration included a successful approved image correction and workload recovery. Incomplete investigations and provider errors are retained in AgentOps rather than counted as completed diagnoses.

## Technology stack

| Layer | Technologies |
|---|---|
| Cloud and infrastructure | AWS EKS, ECR, VPC, EC2, ALB, EBS, Terraform, IAM |
| Container orchestration | Docker, Kubernetes, Helm, Gateway API, EKS Pod Identity, kind |
| Application observability | Prometheus, Alertmanager, Grafana, Loki, Alloy |
| AI and retrieval | Gemini 3.5 Flash-Lite, Gemini embeddings, MCP, RAG, Qdrant |
| Application and data | Python, FastAPI, React, Vite, NGINX, PostgreSQL, SQLAlchemy, Alembic |
| Agent observability | OpenTelemetry, Langfuse, custom evaluation and cost accounting |

## Deployment and demonstration

**[AWS EKS deployment guide →](deployment-guide/README.md)**

The guide covers infrastructure provisioning, image publishing, cloud configuration, observability, runbook indexing, backend and dashboard deployment, Gateway API, incident testing and complete infrastructure teardown.

**[Local incident demo runbook →](docs/demo-runbook.txt)**

<details>
<summary><strong>Infrastructure and monitoring screenshots</strong></summary>

| Evidence | Screenshot |
|---|---|
| Kubernetes workload and platform resources | [AI SRE namespace](screenshots/09-kubernetes/kubernetes-sre-resources.png) |
| Centralized observability stack | [Monitoring namespace](screenshots/09-kubernetes/kubernetes-monitoring-resources.png) |
| Alert configuration | [Prometheus incident rules](screenshots/08-observability/prometheus-incident-rules.png) |
| Workload monitoring | [Grafana metrics](screenshots/08-observability/grafana-workload-monitoring.png) |
| Platform monitoring | [Grafana SRE metrics](screenshots/08-observability/grafana-sre-monitoring.png) |
| Centralized logs | [Grafana Loki](screenshots/08-observability/grafana-loki-logs.png) |

</details>

## Repository structure

```text
agents/            Custom agent, evaluation, budgets and telemetry
backend/           FastAPI API, database, remediation and recovery
dashboard/         React SRE command center
mcp-server/        Allowlisted diagnostic tools and redaction
rag/               Embedding, indexing, retrieval and evaluation
knowledge-base/    Operational runbooks and policies
observability/     Prometheus, Alertmanager, Alloy and Loki configuration
kubernetes/        RBAC, workload, platform and incident simulation manifests
terraform/         AWS networking, EKS, ECR and IAM
deployment-guide/  Step-by-step AWS deployment and cleanup
docs/              Engineering documentation and demo runbook
screenshots/       Architecture and implementation evidence
```

## Next steps

Production hardening would include a durable investigation queue, dedicated remediation workload identity, stronger user authentication and approvals, TLS, HA data services, expanded end-to-end scenario validation and GitOps-integrated remediation. The current implementation intentionally keeps automated execution within a safe laboratory scope.

---

**Built by Sahil Taksande** · [GitHub](https://github.com/sahiltaksande)
