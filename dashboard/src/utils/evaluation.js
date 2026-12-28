export const evaluation = {
  source: 'Historical development benchmarks',

  agent: {
    scenarios: 3,
    variants: [
      {
        name: 'MCP only',
        passed: 54,
        failed: 0,
        skipped: 12,
        passRate: 100,
        tokens: 48713,
        llmRequests: 13,
        mcpCalls: 16,
        latency: 42.921,
        completed: 2,
        estimatedLlmCost: 0.0228573,
      },
      {
        name: 'MCP + RAG',
        passed: 52,
        failed: 2,
        skipped: 12,
        passRate: 96.296296,
        tokens: 41222,
        llmRequests: 10,
        mcpCalls: 13,
        latency: 47.061,
        completed: 1,
        estimatedLlmCost: 0.0193824,
      },
    ],
    tokenReduction: 15.377825,
    estimatedLlmCostReduction: 15.202583,
  },

  rag: {
    queries: 15,
    inDomain: 10,
    outOfDomain: 5,
    top1Accuracy: 100,
    precision: 92.8571,
    recall: 69.4444,
    mrr: 1,
    outOfDomainRejection: 100,
    averageLatencyMs: 1898.933,
    topK: 7,
    threshold: 0.60,
    runbooks: 10,
    chunks: 90,
  },

  optimization: [
    {
      name: 'System prompt compression',
      baseline: 3903,
      optimized: 2700,
      reduction: 30.822444,
      unit: 'bytes',
    },
    {
      name: 'Evidence compression',
      baseline: 42444,
      optimized: 38836,
      reduction: 8.500613,
      unit: 'bytes',
    },
    {
      name: 'Context replay compression',
      baseline: 126303,
      optimized: 112602,
      reduction: 10.847723,
      unit: 'bytes',
    },
  ],

  tools: [
    { name: 'Memory', baseline: 5193, optimized: 3650 },
    { name: 'CrashLoop', baseline: 5193, optimized: 3988 },
    { name: 'ImagePull', baseline: 5193, optimized: 2190 },
    { name: 'CPU', baseline: 5193, optimized: 3088 },
    { name: 'Scheduling', baseline: 5193, optimized: 2190 },
    { name: 'Readiness', baseline: 5193, optimized: 3405 },
  ],

  toolSchemaMeanReduction: 40.589897,
  toolSchemaMaxReduction: 57.827845,
}
