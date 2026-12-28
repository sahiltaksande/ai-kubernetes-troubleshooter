# Agent Evidence Optimization

## Objective

Reduce LLM-facing diagnostic payload size while
preserving diagnostic information and evidence integrity.

## Implementation

File: agents/evidence_optimizer.py

The optimizer implements:

- Redundant transport metadata removal.
- Schema-aware nullable container field omission.
- Payload size comparison before accepting compression.
- Preservation of unknown diagnostic fields.
- Preservation of failed tool responses.
- Preservation of original evidence records.

## Integration

The SRE agent registers original diagnostic evidence
before projecting the response for the investigation LLM.

The evidence registry and report generator retain
the original diagnostic information.

Gemini function call identifiers remain unchanged.

## Historical Benchmark

Six historical investigations containing 29 evidence
records were evaluated without external API requests.

| Metric | Result |
| --- | ---: |
| Original payload bytes | 42444 |
| Metadata-only payload bytes | 40619 |
| Combined optimized bytes | 38836 |
| Metadata bytes saved | 1825 |
| Additional compression bytes saved | 1783 |
| Total bytes saved | 3608 |
| Payload reduction | 8.500613% |
| Schema-compressed records | 6 |

## Validation

- 934 agent regression tests passed.
- 11 integration-class tests passed, including one
  dedicated evidence projection integration test.
- All historical non-null diagnostic values preserved.
- All evidence identifiers preserved.
- Original response objects unchanged.

## Limitations

Historical measurements use reconstructed responses
and local UTF-8 JSON serialization.

Payload byte reduction is not equivalent to measured
provider token reduction or monetary savings.

Null-field omission changes the LLM-facing representation.
The model receives explanatory projection metadata.

Live diagnostic quality, latency and token savings
require comparative evaluation.

The original evidence registry remains uncompressed.

## Benchmark Artifact

.local/agent-evaluation/benchmarks/evidence-optimization-result.json

This artifact remains local and is excluded from Git.
