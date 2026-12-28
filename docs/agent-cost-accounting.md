# Agent Cost Accounting

## Overview

The AI SRE platform implements token-based monetary
cost estimation for investigation, retrieval, indexing,
and semantic evaluation workloads.

The accounting system distinguishes known zero usage
from missing or incomplete usage information.

All monetary values are expressed in USD.

## Accounting Components

| Component | Accounting scope |
|---|---|
| Investigation LLM | Input, output and thinking tokens |
| RAG retrieval | Query embedding tokens |
| Runbook indexing | Document embedding tokens |
| Semantic judge | Evaluation model tokens |
| Combined investigation | Investigation LLM and retrieval |
| Evaluated run | Combined investigation and semantic judge |

Runbook indexing is accounted for separately to avoid
double counting recurring investigation expenses.

## Architecture

    Gemini investigation response
                |
        Usage normalization
                |
        Investigation budget
                |
        LLM pricing calculator
                |
        Investigation LLM cost
                |
                +--- RAG embedding cost
                |
        Combined investigation cost
                |
                +--- Semantic judge cost
                |
        Total evaluated run cost
                |
        Evaluation aggregation
                |
        Variant cost comparison

## Implementation

| Module | Responsibility |
|---|---|
| agents/costing/pricing.py | Generation pricing registry |
| agents/costing/calculator.py | Token-based LLM calculation |
| agents/costing/usage.py | Provider usage normalization |
| agents/costing/investigation_cost.py | Investigation accounting |
| agents/costing/judge_cost.py | Semantic judge accounting |
| agents/costing/evaluation_cost.py | Evaluation cost extraction |
| agents/costing/combined_cost.py | Combined cost calculation |
| agents/costing/aggregation.py | Evaluation cost aggregation |
| agents/costing/comparison.py | Monetary variant comparison |
| rag/providers/embedding_cost.py | Embedding pricing and calculation |
| rag/providers/embedding_usage.py | Embedding usage extraction |
| rag/ingestion/cost_accounting.py | Incremental indexing accounting |

## Pricing Configuration

The current registry contains the following configured
standard list-price rates per million tokens.

| Model | Input | Output | Thinking |
|---|---:|---:|---:|
| gemini-3.5-flash-lite | $0.30 | $2.50 | $2.50 |
| gemini-embedding-2 | $0.20 | N/A | N/A |

Pricing source reference:

https://ai.google.dev/gemini-api/docs/pricing

Registry date: 2026-12-28.

Generation rates remain provisional pending authoritative
verification. Registry values are not actual billing records.

## Calculation

LLM cost:

    input_tokens * input_rate / 1000000
    + output_tokens * output_rate / 1000000
    + thinking_tokens * thinking_rate / 1000000

Embedding cost:

    embedding_input_tokens * embedding_rate / 1000000

Investigation cost:

    investigation_llm_cost + retrieval_embedding_cost

Evaluated run cost:

    investigation_cost + semantic_judge_cost

Monetary calculations use Decimal arithmetic and
eight-decimal-place monetary precision.

## Usage Completeness

The accounting system applies the following safeguards:

- Missing token usage is not treated as zero usage.
- Unreconciled generation token counts produce unknown costs.
- Unknown models do not receive assumed pricing.
- Embedding retries produce unknown cost estimates.
- Disabled retrieval with zero requests has zero cost.
- Semantic evaluation not requested has zero judge expense.
- Missing cost components prevent complete combined totals.
- Invalid negative and non-finite costs are rejected.
- Zero-cost baselines do not produce percentage savings.

## Aggregation

Each monetary aggregate includes:

- known_total
- known_count
- unknown_count
- complete
- total

The complete total is unavailable when any required
component is unknown.

Known subtotals remain available for diagnostic purposes
but must not be presented as complete expenses.

## Variant Comparison

The evaluation framework supports paired monetary
comparisons between MCP-only and MCP plus RAG variants.

Cost comparisons include:

- Baseline cost
- Candidate cost
- Absolute change
- Relative percentage change
- Monetary savings
- Percentage savings
- Comparability status

Incomplete monetary aggregates are not compared.

## Historical Baseline

The historical benchmark contains three paired cases:

- AE001: Healthy workload investigation
- AE002: OOM incident investigation
- AE009: OOM recovery investigation

| Metric | MCP only | MCP + RAG |
|---|---:|---:|
| Investigations | 3 | 3 |
| LLM requests | 13 | 10 |
| Input tokens | 44966 | 38033 |
| Output tokens | 3747 | 3189 |
| Thinking tokens | 0 | 0 |
| Total tokens | 48713 | 41222 |
| Estimated LLM cost | $0.0228573 | $0.0193824 |
| Embedding requests | 0 | 3 |
| Embedding cost | $0 | Unknown |
| Mean latency | 14.307s | 15.687s |
| Applicable check pass rate | 100% | 96.30% |
| Investigation completion | 66.67% | 33.33% |

Historical estimated LLM savings:

    $0.0034749
    15.202583%

Historical token reduction:

    7491 tokens
    15.377825%

The historical RAG embedding usage is unavailable.
Consequently, complete investigation cost savings
cannot be calculated.

These results are descriptive, not proof of causal
optimization effectiveness.

## Benchmark Artifacts

Local benchmark files:

    .local/agent-evaluation/benchmarks/
        pre-optimization-baseline.json
        pre-optimization-monetary-baseline.json

The monetary baseline preserves SHA-256 hashes of
the original evaluation artifacts.

Original historical artifacts remain unchanged.

Local benchmark artifacts are excluded from Git.

## Validation

Full regression results at this milestone:

| Test suite | Passed |
|---|---:|
| Agent framework | 867 |
| RAG framework | 225 |
| Total | 1092 |

Coverage includes:

- Token usage normalization
- Investigation budget accounting
- Generation cost estimation
- Semantic judge cost estimation
- Embedding usage and cost estimation
- Incremental indexing accounting
- Combined cost calculation
- Historical artifact compatibility
- Unknown-cost protection
- Monetary aggregation
- Variant cost comparison

## Limitations

- Estimates are not actual provider invoices.
- Generation pricing requires authoritative verification.
- Free-tier usage and provider discounts are not modeled.
- Cached-token discounts are not modeled.
- Failed requests may have unreported billable usage.
- Failed retrieval and indexing operations may lose
  partial usage accounting.
- Historical per-request usage completeness is unknown.
- Historical provider and model identity are assumed
  from the original investigation configuration.
- Infrastructure and observability costs are excluded.
- Pricing version compatibility is not enforced across
  all comparisons.
- Extreme numerical inputs require additional hardening.
- Live provider embedding usage availability remains
  unverified.
- The historical benchmark contains only three paired
  cases with draft evaluation labels.

## Next Milestone

Use the accounting framework to evaluate prompt,
evidence, conversation context, tool selection,
token budget, report generation and RAG optimization.

Optimization must preserve investigation quality,
evidence integrity and safety.
