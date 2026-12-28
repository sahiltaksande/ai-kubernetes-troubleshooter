# Adaptive Tool Selection

## Objective

Reduce repeated LLM tool declaration overhead
without weakening MCP authorization or diagnostic
quality.

## Components

- agents/tool_selector.py
- agents/tool_expansion.py
- agents/configuration/agent_settings.py
- agents/sre_agent.py
- scripts/benchmark_tool_selection.py

## Configuration

AGENT_ADAPTIVE_TOOLS_ENABLED=false

Adaptive selection remains disabled by default
pending comparative live quality evaluation.

## Implementation

- Deterministic incident classification.
- Six specialized diagnostic profiles.
- Six common diagnostic tools.
- Full fallback for broad or ambiguous incidents.
- Evidence-aware monotonic tool expansion.
- Request-level tool availability enforcement.
- Hidden tool rejection and subsequent expansion.
- Existing MCP authorization preserved.
- Existing argument validation preserved.
- Budget-aware no-evidence fallback.
- Selected schema context accounting.
- Tool selection and expansion tracing.

## Benchmark Results

Actual discovered MCP tool declarations were
serialized using the Gemini SDK representation.

| Scenario | Tools | Bytes | Reduction | Estimated tokens saved |
| --- | ---: | ---: | ---: | ---: |
| Full registry | 16 | 5193 | 0% | 0 |
| Memory | 11 | 3650 | 29.71% | 386 |
| CrashLoopBackOff | 12 | 3988 | 23.20% | 301 |
| ImagePullBackOff | 7 | 2190 | 57.83% | 751 |
| CPU throttling | 9 | 3088 | 40.54% | 526 |
| Scheduling | 7 | 2190 | 57.83% | 751 |
| Readiness | 10 | 3405 | 34.43% | 447 |

Health, recovery, unknown and ambiguous incidents
retain the complete authorized registry.

## Summary

- Scenarios evaluated: 10
- Specialized scenarios: 6
- Full fallback scenarios: 4
- Original schema bytes: 5193
- Original estimated schema tokens: 1298
- Mean specialized reduction: 40.589897%
- Maximum reduction: 57.827845%
- Agent regression test executions: 1059
- LLM requests: 0
- Embedding requests: 0
- MCP diagnostic tool executions: 0

## Security

Tool selection does not grant authorization.

Only discovered and authorized MCP tools can
be exposed to the model.

Previously exposed tools are retained during
expansion.

Hidden tools cannot execute within the original
function call batch.

## Limitations

Keyword classification cannot reliably interpret
all natural language or negated symptoms.

Expansion currently inspects selected structured
container reasons and diagnostic failures.

Initial schema savings may decrease after expansion.

Serialized bytes divided by four is a heuristic,
not actual provider tokenization.

The benchmark does not establish end-to-end token
savings, latency, billing or diagnostic quality.

Live provider compatibility and comparative
quality evaluation remain pending.

## Benchmark Artifact

.local/agent-evaluation/benchmarks/tool-selection-result.json

The benchmark artifact remains excluded from Git.
