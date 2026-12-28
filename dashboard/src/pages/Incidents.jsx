import { useState } from 'react'
import {
  AlertTriangle,
  Search,
  Brain,
  Database,
  BookOpen,
  ChevronRight,
} from 'lucide-react'

import {
  Panel,
  StatusBadge,
  EmptyState,
  MetricCard,
} from '../components/UI'

import {
  formatDate,
  formatCost,
} from '../utils/metrics'

function JsonDetails({ title, data }) {
  return (
    <details className="rounded-lg border border-slate-800 p-4">
      <summary className="cursor-pointer text-sm font-medium">
        {title}
      </summary>
      <pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs text-slate-400">
        {JSON.stringify(data, null, 2)}
      </pre>
    </details>
  )
}

function ReportSection({ title, items }) {
  return (
    <Panel title={title}>
      {items?.length ? (
        <div className="space-y-3">
          {items.map((item, index) => (
            <div
              key={index}
              className="rounded-lg border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300"
            >
              {typeof item === 'string' ? item : (
                Object.entries(item).map(([key, value]) => (
                  <div key={key} className="mb-2 last:mb-0">
                    <span className="mr-2 font-medium text-slate-400">
                      {key.replaceAll('_', ' ')}:
                    </span>
                    {typeof value === 'object'
                      ? JSON.stringify(value)
                      : String(value ?? 'Unavailable')}
                  </div>
                ))
              )}
            </div>
          ))}
        </div>
      ) : (
        <EmptyState message="No information available" />
      )}
    </Panel>
  )
}

export default function Incidents({ incidents }) {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [selectedId, setSelectedId] = useState(null)

  const filtered = incidents.filter((item) => {
    const searchable = [
      item.alertname,
      item.namespace,
      item.pod,
    ].join(' ').toLowerCase()

    return searchable.includes(search.toLowerCase())
      && (filter === 'all' || item.alert_status === filter)
  })

  const selected = filtered.find(
    (item) => item.id === selectedId
  ) || filtered[0]

  const result = selected?.result
  const report = result?.report
  const metrics = result?.metrics || {}

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">
          Incident management
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          AI-assisted investigation and evidence-based diagnosis
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="flex min-w-56 flex-1 items-center gap-2 rounded-lg border border-slate-800 bg-[#101827] px-3">
          <Search size={17} className="text-slate-500" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search incidents..."
            className="w-full bg-transparent py-3 text-sm outline-none"
          />
        </div>

        <select
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          className="rounded-lg border border-slate-800 bg-[#101827] px-4 text-sm"
        >
          <option value="all">All alerts</option>
          <option value="firing">Active</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      <div className="grid items-start gap-5 xl:grid-cols-[340px_minmax(0,1fr)]">
        <Panel title={`Incidents (${filtered.length})`}>
          <div className="space-y-3">
            {filtered.map((item) => (
              <button
                key={item.id}
                onClick={() => setSelectedId(item.id)}
                className={`w-full rounded-lg border p-4 text-left ${
                  selected?.id === item.id
                    ? 'border-blue-500/60 bg-blue-500/10'
                    : 'border-slate-800 hover:bg-slate-800/50'
                }`}
              >
                <div className="flex items-center gap-2">
                  <AlertTriangle
                    size={15}
                    className="shrink-0 text-amber-400"
                  />
                  <span className="min-w-0 flex-1 break-all text-sm font-medium">
                    {item.alertname}
                  </span>
                  <ChevronRight size={14} />
                </div>

                <div className="mt-3 flex flex-wrap gap-2">
                  <StatusBadge status={item.alert_status} />
                  <StatusBadge status={item.status} />
                </div>

                <div className="mt-3 text-xs text-slate-500">
                  {formatDate(item.created_at)}
                </div>
              </button>
            ))}

            {!filtered.length && <EmptyState />}
          </div>
        </Panel>

        {selected ? (
          <div className="min-w-0 space-y-5">
            <Panel title={selected.alertname}>
              <div className="mb-4 flex flex-wrap gap-2">
                <StatusBadge status={selected.alert_status} />
                <StatusBadge status={selected.status} />
                {report?.severity && (
                  <StatusBadge status={report.severity} />
                )}
              </div>

              <div className="grid gap-4 text-sm sm:grid-cols-2">
                {[
                  ['Namespace', selected.namespace],
                  ['Pod', selected.pod],
                  ['Created', formatDate(selected.created_at)],
                  ['Resolved', formatDate(selected.resolved_at)],
                  ['Provider', result?.provider],
                  ['Model', result?.model],
                  ['Trace ID', result?.trace_id],
                  ['Stop reason', result?.stop_reason],
                ].map(([label, value]) => (
                  <div key={label}>
                    <div className="mb-1 text-xs text-slate-500">
                      {label}
                    </div>
                    <div className="break-all">
                      {value || 'Unavailable'}
                    </div>
                  </div>
                ))}
              </div>
            </Panel>

            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                label="LLM requests"
                value={metrics.llm_requests ?? '—'}
                icon={Brain}
              />
              <MetricCard
                label="MCP calls"
                value={metrics.tool_calls ?? '—'}
                icon={Database}
              />
              <MetricCard
                label="Recorded tokens"
                value={metrics.total_tokens?.toLocaleString() ?? '—'}
                detail={metrics.usage_complete === false
                  ? 'Incomplete usage'
                  : undefined}
              />
              <MetricCard
                label="Estimated LLM cost"
                value={formatCost(
                  metrics.cost?.estimated_llm_cost_usd
                )}
              />
            </div>

            <Panel title="AI investigation report">
              {report ? (
                <div className="space-y-5 text-sm">
                  <p className="leading-relaxed text-slate-300">
                    {report.summary}
                  </p>

                  <div className="rounded-lg border border-slate-800 bg-slate-950/40 p-4">
                    <div className="mb-3 font-semibold">
                      Root cause analysis
                    </div>
                    <div className="mb-3 flex flex-wrap gap-2">
                      <StatusBadge status={report.root_cause_status} />
                      <StatusBadge status={report.confidence} />
                    </div>
                    <p className="leading-relaxed text-slate-300">
                      {report.root_cause || 'Root cause not established'}
                    </p>
                  </div>
                </div>
              ) : (
                <EmptyState message="AI report unavailable for this investigation" />
              )}
            </Panel>

            <ReportSection
              title="Observed symptoms"
              items={report?.observed_symptoms}
            />

            <ReportSection
              title="Affected resources"
              items={report?.affected_resources}
            />

            <ReportSection
              title="Supporting evidence"
              items={report?.supporting_evidence}
            />

            <ReportSection
              title="Recommended remediation"
              items={report?.recommended_remediation}
            />

            <ReportSection
              title="Recovery verification steps"
              items={report?.recovery_verification_steps}
            />

            <Panel title="RAG retrieval">
              <div className="mb-4 flex items-center gap-3">
                <BookOpen
                  size={20}
                  className="text-blue-400"
                />
                <StatusBadge status={result?.rag?.status} />
              </div>

              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-xs text-slate-500">
                    Retrieved chunks
                  </p>
                  <p className="mt-1">
                    {metrics.rag?.retrieved_chunks ?? '—'}
                  </p>
                </div>

                <div>
                  <p className="text-xs text-slate-500">
                    Cited references
                  </p>
                  <p className="mt-1">
                    {metrics.cited_runbook_references ?? '—'}
                  </p>
                </div>
              </div>
            </Panel>

            <ReportSection
              title="Runbook references"
              items={report?.runbook_references}
            />

            <ReportSection
              title="Investigation limitations"
              items={report?.limitations}
            />

            <JsonDetails
              title="Raw MCP evidence"
              data={result?.evidence ?? []}
            />

            <JsonDetails
              title="Agent execution trace"
              data={result?.trace ?? []}
            />

            <JsonDetails
              title="Detailed investigation metrics"
              data={metrics}
            />
          </div>
        ) : (
          <Panel>
            <EmptyState message="Select an incident to investigate" />
          </Panel>
        )}
      </div>
    </div>
  )
}
