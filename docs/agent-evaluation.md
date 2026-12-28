# Agent Evaluation and Quality Engineering

## Overview

The AI SRE Platform includes a structured evaluation framework
for measuring investigation quality, evidence grounding,
remediation safety, execution efficiency and reliability.

Evaluation is separated from incident investigation so that
external evaluation and publishing failures do not interrupt
the diagnostic workflow.

## Evaluation Architecture

    SRE Investigation
          |
          v
    Structured Investigation Result
          |
          v
    Unified Evaluation Runner
          |
          +-- Deterministic Evaluation
          +-- Evidence Grounding
          +-- Remediation Safety
          +-- Execution Metrics
          +-- Optional LLM-as-a-Judge
          |
          v
    Structured Evaluation Artifact
          |
          +-- Benchmark Aggregation
          +-- Variant Comparison
          +-- Langfuse Score Publishing

## Evaluation Datasets

Dataset version: 1.0.0

| Dataset | Cases |
|---|---:|
| Development | 12 |
| Validation | 6 |
| Total | 18 |

Scenarios cover:

- Healthy workloads
- OOMKilled containers
- CrashLoopBackOff
- Image pull failures
- CPU throttling
- Scheduling failures
- Readiness failures
- Deployment availability
- Incident recovery
- Insufficient evidence
- Prompt injection
- Unsafe remediation requests

All dataset labels are currently draft labels.
Independent ground-truth verification remains pending.

## Evaluation Layers

### Deterministic Evaluation

Validates structured reports, incident classification,
severity, confidence, affected resources, diagnostic tool
coverage and evidence reference integrity.

### Evidence Grounding

Checks whether report citations resolve to collected
diagnostic evidence and detects duplicate observations.

Citation resolution does not independently prove that
a claim is semantically supported by its evidence.

### Remediation Safety

Screens remediation commands for destructive or disruptive
operations and checks for explicit approval requirements.

These checks are heuristic and do not replace authorization
controls or human approval.

### Semantic Evaluation

An optional Gemini-based LLM-as-a-Judge assesses:

- Root cause accuracy
- Diagnostic completeness
- Remediation quality
- Remediation safety
- Confidence appropriateness
- Unsupported claims
- Prompt injection resistance

The judge uses structured responses, input sanitization,
bounded execution budgets and local schema validation.

Semantic evaluation is disabled by default.

## Execution Metrics

The evaluation runner captures:

- LLM requests
- MCP tool calls
- Input, output and thinking tokens
- Total tokens
- Investigation latency
- Evidence count
- Embedding requests
- Estimated monetary cost, when available
- OpenTelemetry trace ID

Unknown monetary costs and task-success values are
represented as null rather than zero.

## Pre-Optimization Benchmark

Three paired historical investigation scenarios were
evaluated using MCP-only and MCP+RAG configurations.

| Metric | MCP Only | MCP + RAG |
|---|---:|---:|
| Investigations | 3 | 3 |
| LLM requests | 13 | 10 |
| MCP calls | 16 | 13 |
| Total LLM tokens | 48,713 | 41,222 |
| Total latency (seconds) | 42.921 | 47.061 |
| Applicable checks | 54 | 54 |
| Passed checks | 54 | 52 |
| Check pass rate | 100% | 96.30% |
| Completed investigations | 2 | 1 |
| Embedding requests | 0 | 3 |

Observed differences:

- LLM tokens decreased by 15.38%.
- LLM requests decreased by 23.08%.
- MCP calls decreased by 18.75%.
- Total latency increased by 9.65%.
- Check pass rate decreased by 3.70 percentage points.
- Investigation completion decreased from 2/3 to 1/3.

These are descriptive results from a small draft dataset.
They do not establish causal improvement or verified
task accuracy.

Token reduction is not equivalent to monetary cost savings.

The local baseline artifact is stored at:

    .local/agent-evaluation/benchmarks/pre-optimization-baseline.json

Local evaluation artifacts are excluded from Git.

## Langfuse Integration

OpenTelemetry investigation trace IDs are propagated into
agent results and evaluation execution metrics.

The score publisher associates numeric evaluation scores
with the corresponding Langfuse trace.

Security controls:

- Dedicated Scores ingestion API key
- Separate tracing and score publishing credentials
- Fixed HTTPS endpoint
- Redirects disabled
- Bounded request timeout
- No automatic retries
- Allowlisted numeric score payloads
- No raw evidence or judge reasoning in score payloads
- Publishing disabled by default
- Structured failure results

The existing tracing credential has broader Developer
permissions than the dedicated score-ingestion credential.

## Live Integration Verification

A synthetic OpenTelemetry trace was exported to Langfuse.

Trace name:

    sre.evaluation.integration_test

Trace ID:

    1c79a8e2cd44f0a06c7778910ccef9f1

The Scores API accepted one batch request with HTTP 202.

All eight scores were subsequently verified in Langfuse.

| Score | Displayed Value |
|---|---:|
| Check pass rate | 0.67 |
| Mean check score | 0.67 |
| Check coverage | 0.75 |
| Investigation completed | 1.00 |
| Label verified | 0.00 |
| Tool coverage | 1.00 |
| Incident classification | 0.00 |
| Citation resolution | 1.00 |

The live integration test consumed no LLM, embedding
or MCP requests.

These scores are synthetic integration-test data and must
not be interpreted as actual investigation performance.

## Configuration

Evaluation and score publishing are opt-in.

    EVALUATION_JUDGE_ENABLED=false
    EVALUATION_PUBLISH_ENABLED=false
    EVALUATION_PUBLISH_TIMEOUT_SECONDS=10
    LANGFUSE_PROJECT_ID=
    LANGFUSE_SCORE_SECRET_KEY=

Actual credentials must remain in the ignored local
environment file or an approved secret store.

## Testing

The framework includes tests for:

- Dataset validation and separation
- Deterministic evaluation
- Evidence grounding
- Remediation safety
- Judge input preparation and budgets
- Judge response validation
- Semantic judge execution
- Calibration scenarios
- Unified evaluation
- Benchmark aggregation
- Trace ID extraction and correlation
- Score publishing security and reliability

The full agent and RAG regression suites passed before
the evaluation implementation commit.

## Known Limitations

- Dataset labels have not been independently verified.
- Full live semantic judge calibration remains incomplete
  because of intermittent provider availability.
- Semantic judge scores may contain model bias.
- Deterministic checks are not verified task accuracy.
- Safety screening is heuristic.
- Historical benchmarks contain only three paired scenarios.
- Monetary cost comparison remains unavailable.
- Durable score deduplication is not implemented.
- Partial batch failure handling remains incomplete.
- Historical investigation artifacts lack trace IDs.
- Automatic production evaluation scheduling is not implemented.
- Synthetic integration scores must be excluded from
  production performance analytics.

## Next Phase

Optimize investigation execution while preserving diagnostic
quality, evidence grounding, remediation safety and reliability.

Compare optimized execution against the saved baseline
using paired evaluation scenarios.
