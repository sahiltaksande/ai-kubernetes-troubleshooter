import {
  AlertTriangle,
  CheckCircle,
  ShieldCheck,
  Activity,
  Cpu,
  DollarSign,
} from 'lucide-react'

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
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
  formatDate,
} from '../utils/metrics'

export default function Overview({
  incidents,
  remediations,
  canRemediate,
}) {
  const metrics = aggregateMetrics(incidents)

  const active = incidents.filter(
    (item) => item.alert_status === 'firing'
  ).length

  const recovered = remediations.filter(
    (item) => item.recovery_status === 'recovered'
  ).length

  const executed = remediations.filter(
    (item) => item.status === 'executed'
  ).length

  const counts = {}

  incidents.forEach((incident) => {
    const name = incident.alertname.replace(/^SRE/, '')
    counts[name] = (counts[name] || 0) + 1
  })

  const chart = Object.entries(counts).map(
    ([name, count]) => ({ name, count })
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Platform overview</h1>
        <p className="mt-1 text-sm text-slate-400">
          Kubernetes reliability, incident response and AI operations
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <MetricCard
          label="Total incidents"
          value={incidents.length}
          icon={AlertTriangle}
          detail="Persistent incident records"
        />
        <MetricCard
          label="Active alerts"
          value={active}
          icon={Activity}
          detail="Currently firing"
        />
        <MetricCard
          label="Verified recoveries"
          value={canRemediate ? recovered : 'Restricted'}
          icon={CheckCircle}
          detail="Deterministic verification"
        />
        <MetricCard
          label="Executed remediations"
          value={canRemediate ? executed : 'Restricted'}
          icon={ShieldCheck}
          detail="Human-approved operations"
        />
        <MetricCard
          label="Recorded LLM tokens"
          value={metrics.totalTokens.toLocaleString()}
          icon={Cpu}
          detail={`${metrics.completeUsage}/${metrics.investigations} complete usage records`}
        />
        <MetricCard
          label="Estimated LLM cost"
          value={formatCost(metrics.llmCost)}
          icon={DollarSign}
          detail={`${metrics.knownCostRecords}/${metrics.investigations} cost records available`}
        />
      </div>

      <Panel
        title="Incident distribution"
        subtitle="Actual incidents recorded by Alertmanager"
      >
        {chart.length ? (
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart}>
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
                <YAxis
                  allowDecimals={false}
                  stroke="#94a3b8"
                  fontSize={12}
                />
                <Tooltip
                  contentStyle={{
                    background: '#101827',
                    border: '1px solid #334155',
                    borderRadius: 8,
                  }}
                />
                <Bar
                  dataKey="count"
                  fill="#3b82f6"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : <EmptyState />}
      </Panel>

      <Panel title="Recent incidents">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs text-slate-500">
              <tr>
                <th className="pb-3">Alert</th>
                <th className="pb-3">Investigation</th>
                <th className="pb-3">Alert status</th>
                <th className="pb-3">Created</th>
              </tr>
            </thead>
            <tbody>
              {incidents.slice(0, 6).map((incident) => (
                <tr key={incident.id} className="border-b border-slate-800/60">
                  <td className="py-4 pr-4">{incident.alertname}</td>
                  <td className="pr-4">
                    <StatusBadge status={incident.status} />
                  </td>
                  <td className="pr-4">
                    <StatusBadge status={incident.alert_status} />
                  </td>
                  <td className="whitespace-nowrap text-xs text-slate-400">
                    {formatDate(incident.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!incidents.length && <EmptyState />}
        </div>
      </Panel>
    </div>
  )
}
