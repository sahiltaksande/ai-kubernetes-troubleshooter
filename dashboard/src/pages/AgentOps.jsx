import {
  Brain,
  Cpu,
  Clock,
  DollarSign,
  Database,
  BookOpen,
} from 'lucide-react'

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts'

import {
  Panel,
  MetricCard,
  StatusBadge,
  EmptyState,
} from '../components/UI'

import {
  aggregateMetrics,
  formatCost,
} from '../utils/metrics'

const tooltipStyle = {
  background: '#101827',
  border: '1px solid #334155',
  borderRadius: 8,
}

function AnalyticsChart({ data, bars }) {
  if (!data.length) return <EmptyState />

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data}>
          <CartesianGrid
            stroke="#253247"
            strokeDasharray="3 3"
            vertical={false}
          />
          <XAxis
            dataKey="name"
            stroke="#94a3b8"
            fontSize={11}
          />
          <YAxis stroke="#94a3b8" fontSize={11} />
          <Tooltip contentStyle={tooltipStyle} />
          <Legend />
          {bars.map((bar) => (
            <Bar
              key={bar.key}
              dataKey={bar.key}
              name={bar.label}
              fill={bar.color}
              radius={[4, 4, 0, 0]}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function AgentOps({ incidents }) {
  const metrics = aggregateMetrics(incidents)

  const records = incidents
    .filter((item) => item.result?.metrics)
    .slice()
    .reverse()

  const chart = records.map((item, index) => {
    const metric = item.result.metrics

    return {
      name: `INC-${index + 1}`,
      input: metric.input_tokens ?? null,
      output: metric.output_tokens ?? null,
      thinking: metric.thinking_tokens ?? null,
      latency: metric.elapsed_seconds ?? null,
      llm: metric.llm_requests ?? null,
      mcp: metric.tool_calls ?? null,
      cost: metric.cost?.estimated_llm_cost_usd ?? null,
    }
  })

  const retrievedChunks = records.reduce(
    (total, item) =>
      total + (item.result.metrics.rag?.retrieved_chunks ?? 0),
    0
  )

  const embeddingRequests = records.reduce(
    (total, item) =>
      total + (item.result.metrics.rag?.embedding_requests ?? 0),
    0
  )

  const completed = records.filter(
    (item) => item.result.status === 'completed'
  ).length

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">
          AgentOps analytics
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Agent execution, token economics and operational performance
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="LLM requests"
          value={metrics.llmRequests}
          icon={Brain}
        />
        <MetricCard
          label="MCP tool calls"
          value={metrics.toolCalls}
          icon={Database}
        />
        <MetricCard
          label="Recorded tokens"
          value={metrics.totalTokens.toLocaleString()}
          icon={Cpu}
          detail={`${metrics.completeUsage}/${metrics.investigations} complete usage records`}
        />
        <MetricCard
          label="Average latency"
          value={metrics.averageLatency !== null
            ? `${metrics.averageLatency.toFixed(2)}s`
            : '—'}
          icon={Clock}
        />
        <MetricCard
          label="Estimated LLM cost"
          value={formatCost(metrics.llmCost)}
          icon={DollarSign}
          detail={`${metrics.knownCostRecords}/${metrics.investigations} known cost records`}
        />
        <MetricCard
          label="Known embedding cost"
          value={formatCost(metrics.embeddingCost)}
          icon={DollarSign}
        />
        <MetricCard
          label="Retrieved RAG chunks"
          value={retrievedChunks}
          icon={BookOpen}
        />
        <MetricCard
          label="Embedding requests"
          value={embeddingRequests}
          icon={Brain}
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel
          title="Token consumption"
          subtitle="Recorded tokens per investigation"
        >
          <AnalyticsChart
            data={chart}
            bars={[
              { key: 'input', label: 'Input', color: '#3b82f6' },
              { key: 'output', label: 'Output', color: '#10b981' },
              { key: 'thinking', label: 'Thinking', color: '#a78bfa' },
            ]}
          />
        </Panel>

        <Panel
          title="Investigation latency"
          subtitle="Recorded execution duration in seconds"
        >
          <AnalyticsChart
            data={chart}
            bars={[
              { key: 'latency', label: 'Seconds', color: '#38bdf8' },
            ]}
          />
        </Panel>

        <Panel title="LLM and MCP utilization">
          <AnalyticsChart
            data={chart}
            bars={[
              { key: 'llm', label: 'LLM requests', color: '#8b5cf6' },
              { key: 'mcp', label: 'MCP calls', color: '#14b8a6' },
            ]}
          />
        </Panel>

        <Panel
          title="Estimated cost per investigation"
          subtitle="USD · standard uncached list-price estimate"
        >
          <AnalyticsChart
            data={chart}
            bars={[
              { key: 'cost', label: 'Estimated USD', color: '#f59e0b' },
            ]}
          />
        </Panel>
      </div>

      <Panel title="Investigation completion">
        <div className="grid gap-4 sm:grid-cols-3">
          <MetricCard
            label="Investigations with metrics"
            value={records.length}
          />
          <MetricCard
            label="Completed investigations"
            value={completed}
          />
          <MetricCard
            label="Completion rate"
            value={records.length
              ? `${(completed / records.length * 100).toFixed(1)}%`
              : '—'}
          />
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Completion status is not equivalent to diagnostic accuracy.
        </p>
      </Panel>

      <Panel title="Agent execution records">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs text-slate-500">
              <tr>
                {[
                  'Record',
                  'Alert',
                  'Status',
                  'Tokens',
                  'Latency',
                  'Estimated cost',
                  'Usage',
                ].map((label) => (
                  <th key={label} className="p-3">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {records.map((item, index) => {
                const metric = item.result.metrics

                return (
                  <tr
                    key={item.id}
                    className="border-b border-slate-800/60"
                  >
                    <td className="p-3">INC-{index + 1}</td>
                    <td className="p-3">{item.alertname}</td>
                    <td className="p-3">
                      <StatusBadge status={item.result.status} />
                    </td>
                    <td className="p-3">
                      {metric.total_tokens?.toLocaleString() ?? '—'}
                    </td>
                    <td className="p-3">
                      {Number.isFinite(metric.elapsed_seconds)
                        ? `${metric.elapsed_seconds.toFixed(2)}s`
                        : '—'}
                    </td>
                    <td className="p-3">
                      {formatCost(
                        metric.cost?.estimated_llm_cost_usd
                      )}
                    </td>
                    <td className="p-3">
                      <StatusBadge status={metric.usage_complete
                        ? 'completed'
                        : 'incomplete'} />
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>

          {!records.length && <EmptyState />}
        </div>
      </Panel>

      <Panel title="Observability integration">
        <div className="grid gap-4 md:grid-cols-3">
          {[
            ['Langfuse', 'Agent traces and generation telemetry'],
            ['Prometheus', 'Kubernetes metrics and alert rules'],
            ['Loki', 'Container logs and diagnostic evidence'],
          ].map(([name, description]) => (
            <div
              key={name}
              className="rounded-lg border border-slate-800 p-4"
            >
              <h3 className="font-semibold text-blue-400">
                {name}
              </h3>
              <p className="mt-2 text-xs text-slate-400">
                {description}
              </p>
            </div>
          ))}
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Analytics are derived from persisted investigation records.
          Integration availability is not checked by this page.
          Cost estimates are not provider billing totals.
        </p>
      </Panel>
    </div>
  )
}
