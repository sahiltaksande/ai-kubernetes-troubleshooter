export function aggregateMetrics(incidents) {
  const records = incidents
    .map((incident) => incident.result?.metrics)
    .filter(Boolean)

  const sum = (key) =>
    records.reduce((total, metric) =>
      total + (Number.isFinite(metric[key]) ? metric[key] : 0), 0)

  const costs = records
    .map((metric) => metric.cost?.estimated_llm_cost_usd)
    .filter(Number.isFinite)

  const embeddingCosts = records
    .map((metric) => metric.rag?.estimated_embedding_cost_usd)
    .filter(Number.isFinite)

  const durations = records
    .map((metric) => metric.elapsed_seconds)
    .filter(Number.isFinite)

  return {
    investigations: records.length,
    totalTokens: sum('total_tokens'),
    inputTokens: sum('input_tokens'),
    outputTokens: sum('output_tokens'),
    thinkingTokens: sum('thinking_tokens'),
    llmRequests: sum('llm_requests'),
    toolCalls: sum('tool_calls'),
    completeUsage: records.filter(
      (metric) => metric.usage_complete === true
    ).length,
    knownCostRecords: costs.length,
    llmCost: costs.length
      ? costs.reduce((a, b) => a + b, 0)
      : null,
    embeddingCost: embeddingCosts.length
      ? embeddingCosts.reduce((a, b) => a + b, 0)
      : null,
    averageLatency: durations.length
      ? durations.reduce((a, b) => a + b, 0) / durations.length
      : null,
  }
}

export function formatCost(value) {
  return Number.isFinite(value)
    ? `$${value.toFixed(6)}`
    : 'Unavailable'
}

export function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleString()
}
