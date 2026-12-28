import { useState } from 'react'
import { ShieldCheck, Lock } from 'lucide-react'

import {
  Panel,
  StatusBadge,
  EmptyState,
  MetricCard,
} from '../components/UI'

import {
  createRemediation,
  decideRemediation,
  executeRemediation,
  verifyRecovery,
} from '../services/api'

import { formatDate } from '../utils/metrics'

const inputClass =
  'w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm outline-none focus:border-blue-500'

const buttonClass =
  'rounded-lg px-4 py-2 text-sm font-medium disabled:opacity-50'

export default function Remediation({
  incidents,
  remediations,
  token,
  refresh,
}) {
  const [incidentId, setIncidentId] = useState('')
  const [action, setAction] = useState('update_image')
  const [rationale, setRationale] = useState('')
  const [operator, setOperator] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const eligible = incidents.filter(
    (item) =>
      item.alert_status === 'firing' &&
      item.namespace === 'devsecops' &&
      item.pod?.startsWith('sre-test-imagepull-')
  )

  async function perform(operation, successMessage) {
    setBusy(true)
    setError('')
    setMessage('')

    try {
      await operation()
      setMessage(successMessage)
      await refresh()
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Operation failed. Check backend policy and logs.'
      )
    } finally {
      setBusy(false)
    }
  }

  function propose(event) {
    event.preventDefault()

    const payload = {
      incident_id: incidentId,
      action,
      namespace: 'devsecops',
      deployment: 'sre-test-imagepull',
      rationale: rationale.trim(),
    }

    if (action === 'update_image') {
      payload.container = 'nginx'
      payload.image = 'nginx:alpine'
    }

    perform(
      () => createRemediation(payload, token),
      'Proposal submitted for human approval.'
    )
  }

  function decide(id, decision) {
    if (!operator.trim() || !reason.trim()) {
      setError('Enter operator name and decision reason.')
      return
    }

    perform(
      () => decideRemediation(id, {
        decision,
        approved_by: operator.trim(),
        reason: reason.trim(),
      }, token),
      `Decision recorded: ${decision}.`
    )
  }

  function execute(id) {
    if (!window.confirm(
      'Execute this approved operation against the test deployment?'
    )) return

    perform(
      () => executeRemediation(id, token),
      'Execution request completed. Check the recorded outcome.'
    )
  }

  if (!token) {
    return (
      <Panel title="Restricted workspace">
        <div className="flex items-center gap-3 text-slate-400">
          <Lock size={20} />
          Approval credentials are required.
          Disconnect and reconnect with the approval token.
        </div>
      </Panel>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">
          Remediation control center
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Policy-controlled, human-approved Kubernetes operations
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ['Total proposals', remediations.length],
          ['Pending approval', remediations.filter(
            (item) => item.status === 'pending_approval'
          ).length],
          ['Approved', remediations.filter(
            (item) => item.status === 'approved'
          ).length],
          ['Executed', remediations.filter(
            (item) => item.status === 'executed'
          ).length],
        ].map(([label, value]) => (
          <MetricCard
            key={label}
            label={label}
            value={value}
            icon={ShieldCheck}
          />
        ))}
      </div>

      {error && (
        <div className="rounded-lg border border-red-900 bg-red-950/40 p-4 text-sm text-red-400">
          {error}
        </div>
      )}

      {message && (
        <div className="rounded-lg border border-emerald-900 bg-emerald-950/30 p-4 text-sm text-emerald-400">
          {message}
        </div>
      )}

      <Panel
        title="Create remediation proposal"
        subtitle="Restricted to the authorized laboratory deployment"
      >
        <form onSubmit={propose} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-2 block text-xs text-slate-400">
                Active incident
              </label>
              <select
                required
                value={incidentId}
                onChange={(event) => setIncidentId(event.target.value)}
                className={inputClass}
              >
                <option value="">Select eligible incident</option>
                {eligible.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.alertname} — {item.pod}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-xs text-slate-400">
                Remediation action
              </label>
              <select
                value={action}
                onChange={(event) => setAction(event.target.value)}
                className={inputClass}
              >
                <option value="update_image">Correct container image</option>
                <option value="restart_deployment">Restart deployment</option>
              </select>
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/40 p-4 text-sm text-slate-400">
            <p>Namespace: devsecops</p>
            <p>Deployment: sre-test-imagepull</p>
            {action === 'update_image' && (
              <p>Approved image: nginx:alpine</p>
            )}
          </div>

          <textarea
            required
            maxLength={2000}
            value={rationale}
            onChange={(event) => setRationale(event.target.value)}
            placeholder="Explain why this remediation is necessary..."
            rows={3}
            className={inputClass}
          />

          {!eligible.length && (
            <p className="text-xs text-slate-500">
              No active incidents eligible for remediation.
            </p>
          )}

          <button
            disabled={busy || !incidentId || !rationale.trim()}
            className={`${buttonClass} bg-blue-600 hover:bg-blue-500`}
          >
            Submit proposal
          </button>
        </form>
      </Panel>

      <Panel title="Approval identity">
        <div className="grid gap-4 md:grid-cols-2">
          <input
            value={operator}
            maxLength={255}
            onChange={(event) => setOperator(event.target.value)}
            placeholder="Operator name"
            className={inputClass}
          />

          <input
            value={reason}
            maxLength={2000}
            onChange={(event) => setReason(event.target.value)}
            placeholder="Approval or rejection reason"
            className={inputClass}
          />
        </div>

        <p className="mt-3 text-xs text-slate-500">
          Local demonstration identity; not independently authenticated.
        </p>
      </Panel>

      <Panel title="Remediation audit history">
        <div className="space-y-4">
          {remediations.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-slate-800 p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-semibold">
                    {item.action.replaceAll('_', ' ')}
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    {item.namespace}/{item.deployment}
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  <StatusBadge status={item.status} />
                  {item.recovery_status && (
                    <StatusBadge status={item.recovery_status} />
                  )}
                </div>
              </div>

              <p className="my-4 text-sm text-slate-300">
                {item.rationale}
              </p>

              <div className="grid gap-4 text-xs text-slate-400 sm:grid-cols-2">
                <div>Created: {formatDate(item.created_at)}</div>
                <div>Approved by: {item.approved_by || '—'}</div>
                <div>Decision: {item.decision_reason || '—'}</div>
                <div>Executed: {formatDate(item.executed_at)}</div>
              </div>

              <div className="mt-5 flex flex-wrap gap-3">
                {item.status === 'pending_approval' && (
                  <>
                    <button
                      disabled={busy}
                      onClick={() => decide(item.id, 'approve')}
                      className={`${buttonClass} bg-emerald-600`}
                    >
                      Approve
                    </button>

                    <button
                      disabled={busy}
                      onClick={() => decide(item.id, 'reject')}
                      className={`${buttonClass} bg-red-700`}
                    >
                      Reject
                    </button>
                  </>
                )}

                {item.status === 'approved' && (
                  <button
                    disabled={busy}
                    onClick={() => execute(item.id)}
                    className={`${buttonClass} bg-blue-600`}
                  >
                    Execute approved action
                  </button>
                )}

                {item.status === 'executed' && (
                  <button
                    disabled={busy}
                    onClick={() => perform(
                      () => verifyRecovery(item.id, token),
                      'Recovery verification completed.'
                    )}
                    className={`${buttonClass} border border-blue-700 text-blue-400`}
                  >
                    Verify recovery
                  </button>
                )}
              </div>

              {item.execution_result && (
                <details className="mt-4 text-sm text-slate-400">
                  <summary className="cursor-pointer">
                    Execution evidence
                  </summary>
                  <pre className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-slate-950 p-4 text-xs">
                    {JSON.stringify(item.execution_result, null, 2)}
                  </pre>
                </details>
              )}
            </div>
          ))}

          {!remediations.length && <EmptyState />}
        </div>
      </Panel>
    </div>
  )
}
