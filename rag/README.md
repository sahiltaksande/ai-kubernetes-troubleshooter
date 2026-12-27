# Operational Knowledge Retrieval

An evaluated RAG subsystem for the AI-powered Kubernetes SRE platform.

## Architecture

```mermaid
flowchart TD
    A[Operational Runbooks] --> B[Document Validation]
    B --> C[Section-aware Chunking]
    C --> D[Incremental Indexing]
    D --> E[Gemini Embeddings]
    E --> F[(Qdrant)]
    G[Incident Query] --> H[Query Embedding]
    H --> I[Semantic Retrieval]
    F --> I
    I --> J[Similarity and Metadata Filtering]
    J --> K[Bounded Context Builder]
    K --> L[Runbook Context and Citations]
```

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| Schema validation | Pydantic |
| Knowledge base | Markdown and YAML |
| Embedding model | gemini-embedding-2 |
| Embedding dimensions | 768 |
| Vector database | Qdrant |
| Similarity metric | Cosine similarity |
| Evaluation | Custom Python framework |
| Testing | unittest |

## Knowledge Base

Ten operational runbooks covering:

- Image pull failures
- CrashLoopBackOff
- OOMKilled
- CPU saturation and throttling
- Pod scheduling failures
- Readiness probe failures
- Deployment unavailability
- Incident recovery verification
- Safe remediation policies
- Alert correlation

The ingestion pipeline produces 90 deterministic,
section-aware chunks with stable identifiers and content hashes.

## Engineering Features

- Validated document ingestion
- Deterministic section-aware chunking
- Incremental vector indexing
- Embedding rate limiting and bounded retries
- Persistent Qdrant storage
- Metadata-filtered semantic retrieval
- Duplicate context elimination
- Context budget enforcement
- Versioned runbook citations
- Automated retrieval evaluation
- Cached hyperparameter optimization

## Optimized Configuration

| Parameter | Value |
|---|---:|
| Default Top-K | 7 |
| Maximum Top-K | 20 |
| Similarity threshold | 0.60 |
| Maximum context characters | 6000 |
| Embedding dimensions | 768 |
| Embedding requests per minute | 30 |

## Evaluation Results

Evaluated using 30 development queries and 15 additional
validation queries.

| Metric | Baseline | Optimized | Validation |
|---|---:|---:|---:|
| Top-1 accuracy | 100% | 100% | 100% |
| Precision@K | 94.40% | 92.57% | 92.86% |
| Recall@K | 46.00% | 63.11% | 69.44% |
| MRR | 1.00 | 1.00 | 1.00 |
| Runbook coverage | 94% | 96% | 100% |
| Section coverage | 66% | 94% | 95% |
| Out-of-domain rejection | 0% | 100% | 100% |
| Estimated context tokens | 744 | 885 | 742 |

Precision uses K as its denominator.
Chunk relevance is based on expected runbook membership.
Section relevance is evaluated separately.

## Hyperparameter Optimization

- 60 retrieval configurations evaluated.
- 30 configurations met development acceptance criteria.
- Quality-first configuration: K=9, threshold=0.60.
- Balanced configuration: K=7, threshold=0.60.
- Selected balanced configuration reduces estimated context
  consumption by 18.76% compared with the quality-first option.

## Resource Optimization

Candidate caching enabled evaluation of 60 configurations
using only 30 logical embedding requests.

Compared with 1800 requests for independent candidate
collection across all configurations, this represents a
98.33% reduction in logical embedding requests.

Incremental indexing also avoids embedding unchanged chunks.

These are request and estimated token measurements,
not measured monetary savings.

## Validation Performance

- Average candidate retrieval latency: 1898.93 ms.
- P95 candidate retrieval latency: 2047 ms.
- Average estimated context tokens: 742.
- Validation embedding API attempts: 15.
- Regression tests passed: 193.

## Local Execution

Start Qdrant:

    docker compose -f rag/vector-store/docker-compose.yaml up -d

Index the knowledge base:

    python -m rag.ingestion.index_cli

Run live evaluation:

    python -m rag.evaluation.evaluation_cli --mode live --top-k 7 --score-threshold 0.60

Replay cached candidates:

    python -m rag.evaluation.evaluation_cli --mode replay --top-k 7 --score-threshold 0.60

Run hyperparameter optimization:

    python -m rag.evaluation.optimizer

Run regression tests:

    python -m unittest discover -s rag/tests -q

## Safety

Retrieved runbooks provide advisory operational knowledge,
not live cluster evidence.

Infrastructure changes require human approval.
Retrieved content must be treated as untrusted data.

## Limitations

- Small, manually labelled evaluation datasets.
- Retrieval accuracy is not equivalent to agent accuracy.
- Candidate replay approximates alternative live searches.
- Latency includes embedding rate-limiter waiting time.
- Context token counts are estimates.
- Similarity filtering cannot guarantee domain rejection.
- Local Qdrant is not a highly available production service.
- End-to-end agent grounding requires separate evaluation.

## Integration Status

Standalone RAG: implemented and tested.

SRE agent integration, distributed tracing, agent evaluation
and actual LLM cost monitoring: planned.
