# Agent RAG Integration

## Overview

The SRE agent combines live Kubernetes diagnostics
through MCP with semantic retrieval of operational
runbooks through Qdrant and Gemini embeddings.

Retrieved knowledge is advisory. Incident conclusions
must be supported by live diagnostic evidence.

## Investigation Workflow

1. Receive an incident description.
2. Retrieve relevant operational runbooks.
3. Construct bounded runbook context.
4. Provide context to the investigation model.
5. Execute authorized read-only MCP tools.
6. Register collected diagnostic evidence.
7. Generate a structured incident report.
8. Validate evidence and runbook references.
9. Return investigation metrics and execution traces.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| AGENT_RAG_ENABLED | true | Enable runbook retrieval |
| AGENT_RAG_TIMEOUT_SECONDS | 20 | Retrieval waiting budget |
| AGENT_RAG_MAX_REQUESTS | 1 | Retrieval requests per investigation |
| AGENT_RAG_FAILURE_MODE | continue | Retrieval failure policy |
| RAG_DEFAULT_TOP_K | 7 | Maximum default retrieved chunks |
| RAG_SCORE_THRESHOLD | 0.60 | Minimum similarity threshold |
| RAG_MAX_CONTEXT_CHARACTERS | 6000 | Context character budget |

## Reliability and Safety

- Read-only vector retrieval.
- Restricted Kubernetes service account.
- Authorized MCP diagnostic tools.
- One retrieval request per investigation.
- Bounded investigation duration and token budget.
- Configurable retrieval failure handling.
- Structured report validation.
- No autonomous infrastructure modifications.
- Runbook content treated as untrusted advisory knowledge.

## Evidence and Runbook References

Evidence identifiers such as E1 and E2 represent
collected live diagnostic evidence.

Runbook identifiers such as R1 and R2 represent
retrieved operational knowledge.

Runbook references cannot replace live evidence.

Reference validation checks identifier availability
and duplication, but does not establish semantic
correctness of every cited claim.

## Live Comparative Evaluation

Three paired scenarios were evaluated using
MCP-only and MCP with RAG.

### LLM Token Consumption

| Scenario | MCP-only | MCP + RAG | Reduction |
|---|---:|---:|---:|
| Healthy cluster | 16617 | 11393 | 31.44% |
| Active OOMKilled | 15522 | 15999 | -3.07% |
| OOM recovery | 16574 | 13830 | 16.56% |
| Total | 48713 | 41222 | 15.38% |

### Investigation Latency

| Scenario | MCP-only | MCP + RAG |
|---|---:|---:|
| Healthy cluster | 17.171s | 16.390s |
| Active OOMKilled | 12.015s | 15.453s |
| OOM recovery | 13.735s | 15.218s |
| Total | 42.921s | 47.061s |

### Aggregate Results

| Metric | MCP-only | MCP + RAG |
|---|---:|---:|
| Investigations | 3 | 3 |
| Completed investigations | 2 | 1 |
| Validated reports | 3 | 3 |
| LLM requests | 13 | 10 |
| MCP calls | 16 | 13 |
| Embedding requests | 0 | 3 |
| Runbook citations | 0 | 8 |

## Findings

- Both modes correctly identified healthy workloads.
- Both modes identified the OOMKilled failure.
- MCP-only identified unbounded memory allocation
  using previous container logs.
- RAG provided capacity-aware remediation guidance.
- Both modes reported recovered container memory
  usage of 20.19 MiB against a 64 MiB limit.
- RAG reduced aggregate LLM token consumption by
  15.38% across these particular investigations.
- RAG increased aggregate latency by approximately
  9.65%.
- RAG did not consistently improve diagnostic
  completeness.

## Known Limitations

- Only three paired live scenarios were evaluated.
- Investigations were sequential rather than controlled
  against identical recorded evidence.
- Token estimates are approximate.
- Embedding costs and actual monetary costs were
  not included in the token reduction calculation.
- Citation validation does not guarantee semantic
  correctness.
- Repeated runbook context increases prompt size.
- Budget reservation can stop essential diagnostics.
- Recovery classification needs improved alert correlation.
- Retrieval timeout does not guarantee cancellation
  of the underlying synchronous worker.
- Full retrieved context remains in local investigation
  results and requires sanitization before external exposure.

## Planned Improvements

- OpenTelemetry distributed tracing.
- Langfuse agent observability.
- Quality-aware agent evaluation.
- Adaptive retrieval.
- Context and evidence compression.
- Diagnostic tool prioritization.
- Token and monetary cost optimization.
- Improved recovery verification and alert correlation.

## Security

API keys, Kubernetes credentials and raw evaluation
results are excluded from version control.

Local evaluation artifacts are stored under:

.local/agent-evaluation/

