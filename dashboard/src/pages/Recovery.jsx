import {
  CheckCircle,
  XCircle,
  Activity,
  ShieldCheck,
  Lock,
} from 'lucide-react'

import {
  Panel,
  MetricCard,
  StatusBadge,
  EmptyState,
} from '../components/UI'

import { formatDate } from '../utils/metrics'

export default function Recovery({ remediations, canRemediate }) {
  const executed = remediations.filter(
    (item) => item.status === 'executed'
  )

  const recovered = executed.filter(
    (item) => item.recovery_status === 'recovered'
  )

  const verified = executed.filter(
    (item) => item.execution_result?.recovery_verification
  )

  if (!canRemediate) {
    return (
      <Panel title="Restricted workspace">
        <div className="flex items-center gap-3 text-slate-400">
          <Lock size={20} />
          Approval credentials are required to view recovery records.
        </div>
      </Panel>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">
          Recovery verification
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Deterministic validation of Kubernetes workload recovery
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Executed actions"
          value={executed.length}
          icon={Activity}
        />
        <MetricCard
          label="Verified actions"
          value={verified.length}
          icon={ShieldCheck}
        />
        <MetricCard
          label="Recovered"
          value={recovered.length}
          icon={CheckCircle}
        />
        <MetricCard
          label="Verified recovery rate"
          value={verified.length
            ? `${(recovered.length / verified.length * 100).toFixed(0)}%`
            : '—'}
          detail={`${recovered.length}/${verified.length} verified actions`}
        />
      </div>

      {executed.map((item) => {
        const verification =
          item.execution_result?.recovery_verification

        const checks = Object.entries(
          verification?.checks || {}
        )

        const passed = checks.filter(
          ([, value]) => value === true
        ).length

        return (
          <Panel
            key={item.id}
            title={item.deployment}
            subtitle={`${item.namespace} · ${item.action}`}
          >
            <div className="mb-5 flex flex-wrap items-center gap-3">
              <StatusBadge status={item.recovery_status} />

              <span className="text-xs text-slate-500">
                Verified: {formatDate(verification?.verified_at)}
              </span>
            </div>

            {verification ? (
              <div className="space-y-5">
                <div className="rounded-lg border border-slate-800 bg-slate-950/40 p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">
                      Recovery checks
                    </span>
                    <span className="text-xl font-bold text-emerald-400">
                      {passed}/{checks.length}
                    </span>
                  </div>

                  <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className="h-full rounded-full bg-emerald-500"
                      style={{
                        width: `${checks.length
                          ? passed / checks.length * 100
                          : 0}%`,
                      }}
                    />
                  </div>
                </div>

                <div className="grid gap-3 md:grid-cols-2">
                  {checks.map(([name, value]) => (
                    <div
                      key={name}
                      className="flex items-center gap-3 rounded-lg border border-slate-800 p-4 text-sm"
                    >
                      {value === true ? (
                        <CheckCircle
                          size={19}
                          className="shrink-0 text-emerald-400"
                        />
                      ) : (
                        <XCircle
                          size={19}
                          className="shrink-0 text-red-400"
                        />
                      )}

                      <span>{name.replaceAll('_', ' ')}</span>
                    </div>
                  ))}
                </div>

                <div className="grid gap-4 md:grid-cols-3">
                  <MetricCard
                    label="Verification method"
                    value={verification.verification_method || '—'}
                  />
                  <MetricCard
                    label="LLM requests"
                    value={verification.llm_requests ?? '—'}
                    detail="Recovery validation"
                  />
                  <MetricCard
                    label="Alert status"
                    value={verification.alert_status || '—'}
                  />
                </div>

                <div className="grid gap-4 md:grid-cols-2">
                  <div className="rounded-lg border border-slate-800 p-4">
                    <h3 className="mb-4 text-sm font-medium">
                      Replica health
                    </h3>

                    {Object.entries(
                      verification.replicas || {}
                    ).map(([name, value]) => (
                      <div
                        key={name}
                        className="flex justify-between border-b border-slate-800 py-2 text-sm"
                      >
                        <span className="text-slate-400">
                          {name.replaceAll('_', ' ')}
                        </span>
                        <span>{String(value)}</span>
                      </div>
                    ))}
                  </div>

                  <div className="rounded-lg border border-slate-800 p-4">
                    <h3 className="mb-4 text-sm font-medium">
                      Deployed container images
                    </h3>
                    <pre className="whitespace-pre-wrap break-all text-xs text-slate-300">
                      {JSON.stringify(verification.images, null, 2)}
                    </pre>
                  </div>
                </div>

                <details className="text-sm text-slate-400">
                  <summary className="cursor-pointer">
                    Complete verification evidence
                  </summary>
                  <pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-slate-950 p-4 text-xs">
                    {JSON.stringify(verification, null, 2)}
                  </pre>
                </details>
              </div>
            ) : (
              <EmptyState message="Recovery verification has not been recorded." />
            )}
          </Panel>
        )
      })}

      {!executed.length && (
        <Panel>
          <EmptyState message="No executed remediation records" />
        </Panel>
      )}
    </div>
  )
}
