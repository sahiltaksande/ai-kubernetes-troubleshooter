import {
  ClipboardCheck,
  Target,
  Cpu,
  TrendingDown,
  BookOpen,
  ShieldCheck,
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
} from '../components/UI'

import { evaluation as data } from '../utils/evaluation'

const tooltipStyle = {
  background: '#101827',
  border: '1px solid #334155',
  borderRadius: 8,
}

export default function Evaluation() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">
          Agent evaluation
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Reliability, retrieval quality and optimization benchmarks
        </p>
      </div>

      <div className="rounded-lg border border-slate-700 bg-slate-900 p-4 text-sm text-slate-400">
        Historical development benchmark snapshot.
        Results are based on limited, draft-labelled evaluation cases
        and offline optimization measurements.
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="MCP + RAG check pass rate"
          value={`${data.agent.variants[1].passRate.toFixed(2)}%`}
          detail="52 of 54 applicable checks"
          icon={ClipboardCheck}
        />
        <MetricCard
          label="RAG retrieval precision"
          value={`${data.rag.precision.toFixed(2)}%`}
          icon={Target}
        />
        <MetricCard
          label="Observed token reduction"
          value={`${data.agent.tokenReduction.toFixed(2)}%`}
          detail="Three paired development scenarios"
          icon={Cpu}
        />
        <MetricCard
          label="Estimated LLM cost reduction"
          value={`${data.agent.estimatedLlmCostReduction.toFixed(2)}%`}
          detail="Excludes embedding costs"
          icon={TrendingDown}
        />
      </div>

      <Panel
        title="Agent comparison"
        subtitle="MCP-only investigation versus MCP with RAG"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs text-slate-500">
              <tr>
                <th className="p-3">Metric</th>
                {data.agent.variants.map((variant) => (
                  <th key={variant.name} className="p-3">
                    {variant.name}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {[
                ['Passed checks', 'passed'],
                ['Failed checks', 'failed'],
                ['Skipped checks', 'skipped'],
                ['Applicable check pass rate', 'passRate', '%'],
                ['Total tokens', 'tokens'],
                ['LLM requests', 'llmRequests'],
                ['MCP calls', 'mcpCalls'],
                ['Total latency', 'latency', 's'],
                ['Completed scenarios', 'completed'],
                ['Estimated LLM cost', 'estimatedLlmCost', 'USD'],
              ].map(([label, key, unit]) => (
                <tr
                  key={key}
                  className="border-b border-slate-800/60"
                >
                  <td className="p-3 text-slate-400">{label}</td>

                  {data.agent.variants.map((variant) => (
                    <td key={variant.name} className="p-3">
                      {variant[key].toLocaleString(undefined, {
                        maximumFractionDigits: 7,
                      })}{unit ? ` ${unit}` : ''}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Three scenarios per variant. Check pass rate is not
          equivalent to task success or root-cause accuracy.
          The comparison does not establish a causal improvement.
        </p>
      </Panel>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel title="Token comparison">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.agent.variants}>
                <CartesianGrid
                  stroke="#253247"
                  vertical={false}
                  strokeDasharray="3 3"
                />
                <XAxis
                  dataKey="name"
                  stroke="#94a3b8"
                  fontSize={12}
                />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar
                  dataKey="tokens"
                  name="Total tokens"
                  fill="#3b82f6"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Estimated LLM cost comparison">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.agent.variants}>
                <CartesianGrid
                  stroke="#253247"
                  vertical={false}
                  strokeDasharray="3 3"
                />
                <XAxis
                  dataKey="name"
                  stroke="#94a3b8"
                  fontSize={12}
                />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar
                  dataKey="estimatedLlmCost"
                  name="Estimated USD"
                  fill="#10b981"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <Panel
        title="RAG retrieval evaluation"
        subtitle="15 validation queries · 10 in-domain and 5 out-of-domain"
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[
            ['Top-1 accuracy', `${data.rag.top1Accuracy}%`],
            ['Precision', `${data.rag.precision.toFixed(2)}%`],
            ['Recall', `${data.rag.recall.toFixed(2)}%`],
            ['Mean reciprocal rank', data.rag.mrr.toFixed(2)],
            ['Out-of-domain rejection', `${data.rag.outOfDomainRejection}%`],
            ['Average retrieval latency', `${(data.rag.averageLatencyMs / 1000).toFixed(2)}s`],
            ['Indexed runbooks', data.rag.runbooks],
            ['Indexed chunks', data.rag.chunks],
          ].map(([label, value]) => (
            <MetricCard
              key={label}
              label={label}
              value={value}
              icon={BookOpen}
            />
          ))}
        </div>

        <div className="mt-5 rounded-lg border border-slate-800 p-4 text-sm text-slate-400">
          Selected retrieval configuration:
          Top-K = {data.rag.topK},
          similarity threshold = {data.rag.threshold.toFixed(2)}.
        </div>
      </Panel>

      <Panel
        title="Context optimization"
        subtitle="Offline serialized payload measurements"
      >
        <div className="space-y-6">
          {data.optimization.map((item) => (
            <div key={item.name}>
              <div className="mb-3 flex justify-between gap-3">
                <span className="text-sm">{item.name}</span>
                <span className="text-sm font-semibold text-emerald-400">
                  {item.reduction.toFixed(2)}% reduction
                </span>
              </div>

              <div className="mb-2 h-3 rounded-full bg-slate-700" />

              <div className="h-3 overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-blue-500"
                  style={{
                    width: `${item.optimized / item.baseline * 100}%`,
                  }}
                />
              </div>

              <p className="mt-2 text-xs text-slate-500">
                {item.baseline.toLocaleString()} → {' '}
                {item.optimized.toLocaleString()} {item.unit}
              </p>
            </div>
          ))}
        </div>

        <p className="mt-5 text-xs text-slate-500">
          These measurements represent payload reductions,
          not directly measured provider billing savings.
        </p>
      </Panel>

      <Panel
        title="Adaptive MCP tool selection"
        subtitle="Serialized tool schema size by incident profile"
      >
        <div className="mb-5 grid gap-4 md:grid-cols-2">
          <MetricCard
            label="Mean schema reduction"
            value={`${data.toolSchemaMeanReduction.toFixed(2)}%`}
            icon={TrendingDown}
          />
          <MetricCard
            label="Maximum schema reduction"
            value={`${data.toolSchemaMaxReduction.toFixed(2)}%`}
            icon={TrendingDown}
          />
        </div>

        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.tools}>
              <CartesianGrid
                stroke="#253247"
                vertical={false}
                strokeDasharray="3 3"
              />
              <XAxis
                dataKey="name"
                stroke="#94a3b8"
                fontSize={11}
              />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend />
              <Bar
                dataKey="baseline"
                name="Full schema (bytes)"
                fill="#64748b"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                dataKey="optimized"
                name="Selected schema (bytes)"
                fill="#3b82f6"
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Offline schema benchmark. Adaptive selection remains
          experimental; live comparative performance is not established.
        </p>
      </Panel>

      <Panel title="Evaluation methodology">
        <div className="grid gap-4 md:grid-cols-2">
          {[
            ['Deterministic evaluation', 'Report structure, expected fields and diagnostic tool coverage'],
            ['Grounding evaluation', 'Evidence identifiers and runbook reference validation'],
            ['Safety evaluation', 'Unsafe recommendations and approval requirements'],
            ['Semantic evaluation', 'Optional LLM-as-judge assessment of report quality'],
          ].map(([title, description]) => (
            <div
              key={title}
              className="rounded-lg border border-slate-800 p-4"
            >
              <div className="flex items-center gap-2">
                <ShieldCheck
                  size={18}
                  className="text-blue-400"
                />
                <h3 className="text-sm font-medium">{title}</h3>
              </div>

              <p className="mt-3 text-xs leading-relaxed text-slate-400">
                {description}
              </p>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  )
}
