# Agent Context Optimization

## Objective

Reduce unnecessary LLM context overhead while
preserving diagnostic information, conversation
integrity and existing budget safeguards.

## Components

- agents/context_accounting.py
- agents/investigation_prompt.py
- agents/report_generator.py
- agents/evidence_optimizer.py
- agents/sre_agent.py
- scripts/benchmark_context_growth.py

## Implemented Optimizations

- Compact investigation and report JSON serialization.
- Component-level UTF-8 payload accounting.
- System prompt and tool declaration measurements.
- Conversation history classification.
- Tool response counting.
- Investigation budget trace integration.
- Report reservation context accounting.
- Final report context accounting.
- Reuse of investigation context measurements.

## Budget Estimation

The existing estimation formula remains unchanged:

Estimated total tokens =
floor(serialized UTF-8 bytes / 4)
+ reserved output tokens
+ 512 safety buffer tokens.

This is a heuristic rather than provider tokenization.

## Historical Context Growth Benchmark

The benchmark replays seven historical evidence
records using eight synthetic sequential requests.

| Metric | Result |
| --- | ---: |
| Original cumulative bytes | 126303 |
| Optimized cumulative bytes | 112602 |
| Cumulative bytes saved | 13701 |
| Cumulative reduction | 10.847723% |
| Estimated input tokens saved | 3426 |
| External API requests | 0 |

## Validation

- 990 agent regression test executions passed.
- Original evidence records preserved.
- Function call identifiers preserved.
- Native conversation history retained.
- Existing budget estimation formula retained.
- Accounting output contains sizes and counts.

## Limitations

The benchmark uses synthetic tool declarations and
sequential function exchanges.

It does not reproduce original provider conversations,
parallel calls, thought signatures or billing behavior.

Actual token savings, latency and diagnostic quality
require comparative live evaluation.

Conversation history is not pruned or summarized.

Future evidence growth is not fully accounted for
in the current report budget reservation.

## Benchmark Artifact

.local/agent-evaluation/benchmarks/context-growth-result.json

The benchmark artifact remains local and excluded
from Git.
