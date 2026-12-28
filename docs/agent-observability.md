# Agent Observability and Reliability

## Overview

The AI SRE platform uses OpenTelemetry for distributed tracing
and Langfuse for centralized AI observability.

The instrumentation provides visibility into investigation
execution, LLM usage, MCP diagnostic calls, RAG retrieval,
latency and estimated inference costs.

Telemetry remains separate from the agent's diagnostic
and decision-making logic.

## Architecture

```mermaid
flowchart TD
    A[SRE Agent] --> B[Investigation Span]
    B --> C[LLM Generation]
    B --> D[MCP Diagnostic Tools]
    B --> E[RAG Retrieval]
    E --> F[Embedding Provider]
    E --> G[Qdrant Vector Search]
    E --> H[Context Builder]
    C --> I[Metadata Policy]
    D --> I
    F --> I
    G --> I
    H --> I
    I --> J[OpenTelemetry SDK]
    J --> K[OTLP HTTP Exporter]
    K --> L[Langfuse]
```

## Technology Stack

| Component | Technology |
|---|---|
| Instrumentation | OpenTelemetry Python SDK |
| Export protocol | OTLP over HTTP |
| AI observability | Langfuse |
| LLM | Gemini 3.5 Flash-Lite |
| Embedding model | Gemini Embedding 2 |
| Vector database | Qdrant |
| Diagnostic tools | Model Context Protocol |
| Testing | Python unittest |

## Trace Hierarchy

```text
sre.investigation
├── rag.retrieve
│   ├── rag.dependencies
│   ├── rag.client_initialization
│   ├── rag.collection_check
│   ├── rag.embedding
│   ├── rag.vector_search
│   ├── rag.context_build
│   └── rag.client_cleanup
├── llm.investigation
├── mcp.tool
├── llm.investigation
├── mcp.tool
└── llm.report_generation
```

The number of LLM and MCP spans varies according to
investigation requirements and execution budgets.

## Telemetry Configuration

| Mode | Behaviour |
|---|---|
| disabled | Uses a no-op tracer |
| console | Exports spans to standard output |
| otlp | Exports spans to an OTLP-compatible endpoint |

| Environment Variable | Purpose |
|---|---|
| TELEMETRY_MODE | Export mode |
| TELEMETRY_SERVICE_NAME | Service identification |
| TELEMETRY_ENVIRONMENT | Deployment environment |
| TELEMETRY_SAMPLE_RATIO | Root trace sampling ratio |
| TELEMETRY_OTLP_ENDPOINT | Export endpoint |
| TELEMETRY_OTLP_HEADERS | Export authentication |
| TELEMETRY_EXPORT_TIMEOUT_SECONDS | Export timeout |

Credentials are supplied through environment configuration.
The local .env file is excluded from version control.

## Metrics Captured

### Investigation

- Investigation status
- LLM request count
- MCP tool call count
- Total token consumption
- Investigation duration
- Remaining token budget
- Evidence count
- Report availability

### LLM

- Model and provider
- Input, output and thinking tokens
- Generation duration
- Requested tool count
- Finish reason
- Estimated inference cost through Langfuse

### MCP

- Tool name
- Execution success
- Execution latency
- Evidence acceptance
- Request number

Successful tool execution is distinguished from successful
evidence storage.

### RAG

- Retrieval duration
- Embedding requests and attempts
- Embedding latency
- Vector search latency
- Retrieved and included chunks
- Context size
- Estimated context tokens
- Available and cited runbook references

## Security Controls

A centralized metadata policy validates attribute names,
data types, numeric ranges and permitted string values.

Unknown attributes are rejected by default.

The instrumentation intentionally excludes:

- Raw incident descriptions
- LLM prompts and generated reports
- Kubernetes logs
- MCP tool arguments and evidence payloads
- Embedding vectors
- Retrieved runbook content
- API credentials

Raw exception messages and stack traces are not
automatically attached to application spans.

These controls reduce accidental telemetry disclosure.
They are not a comprehensive data-loss prevention system.

## Reliability Controls

- Failed telemetry initialization falls back to a no-op tracer.
- Metadata extraction failures are isolated where possible.
- Original application exceptions and cancellation are preserved.
- Exporter flush failures return a failure indicator.
- Shutdown is idempotent.
- Ordinary shutdown exceptions are isolated.
- Explicit initialization, flushing and shutdown are supported.

## Test Coverage

| Test suite | Passing tests |
|---|---:|
| Telemetry manager | 13 |
| Telemetry reliability | 15 |
| RAG instrumentation | 7 |
| Metadata policy | 14 |
| Telemetry lifecycle | 9 |
| Total dedicated observability tests | 58 |

The complete agent regression suite passed 327 tests.

Tests cover configuration, authentication header parsing,
span relationships, metadata validation, failure isolation,
concurrency, cancellation and exporter lifecycle behaviour.

## Live Validation

A real Kubernetes health investigation was executed using
Gemini, MCP, Qdrant and Langfuse.

| Metric | Observed value |
|---|---:|
| Investigation duration | 12.234 seconds |
| Total trace duration | 14.24 seconds |
| Trace observations | 17 |
| LLM requests | 3 |
| MCP calls | 4 |
| Input tokens | 10362 |
| Output tokens | 663 |
| Total tokens | 11025 |
| Evidence records | 4 |
| RAG retrieval duration | 3259.12 ms |
| Embedding duration | 546.81 ms |
| Vector search duration | 47 ms |
| Retrieved chunks | 7 |
| Included chunks | 7 |
| Estimated LLM cost | USD 0.004767 |
| Report generated | Yes |
| Investigation status | Incomplete |
| Telemetry degraded | False |
| Flush returned | True |
| Langfuse ingestion | Verified |

## Cost Analysis

| Generation | Estimated cost |
|---|---:|
| Investigation request 1 | USD 0.000914 |
| Investigation request 2 | USD 0.001250 |
| Report generation | USD 0.002603 |
| Total | USD 0.004767 |

Report generation accounted for approximately 54.6 percent
of estimated LLM costs in this investigation.

This provides a baseline for subsequent agent cost
optimization experiments.

The estimates are not verified provider billing charges
and do not include embedding or infrastructure costs.

## Project Structure

```text
agents/
├── configuration/
│   └── telemetry_settings.py
├── observability/
│   ├── __init__.py
│   ├── telemetry.py
│   ├── instrumentation.py
│   ├── rag_instrumentation.py
│   └── metadata_policy.py
├── tests/
│   ├── test_telemetry.py
│   ├── test_telemetry_reliability.py
│   ├── test_rag_instrumentation.py
│   ├── test_metadata_policy.py
│   └── test_telemetry_lifecycle.py
├── rag_service.py
└── sre_agent.py
```

## Known Limitations

- Initialization does not automatically retry after entering
  degraded mode.
- Successful flushing does not guarantee remote ingestion.
- Actual network outage resilience requires further testing.
- Console export currently uses standard output.
- Metadata allowlisting does not intercept arbitrary direct
  OpenTelemetry calls or all resource attributes.
- Supported model names require explicit policy updates.
- MCP tracing currently represents client-side execution.
- Embedding costs are excluded from the LLM cost total.
- A completed trace does not imply an accurate diagnosis.
- Individual live measurements do not establish consistent
  performance improvements.
- Application lifecycle integration remains pending.
- Evidence-limit telemetry requires a dedicated orchestration
  regression test.

## Future Improvements

- Automated agent evaluation
- Diagnostic accuracy and evidence quality scoring
- Cost per investigation tracking
- Token and context optimization
- Alert-triggered investigations
- Persistent investigation history
- Human-approved remediation
- Production API lifecycle integration
