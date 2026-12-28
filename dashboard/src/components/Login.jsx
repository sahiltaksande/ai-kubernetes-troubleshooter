import { useState } from 'react'
import { Activity, ShieldCheck } from 'lucide-react'

export default function Login({ connect, error, loading }) {
  const [incidentToken, setIncidentToken] = useState('')
  const [approvalToken, setApprovalToken] = useState('')

  function submit(event) {
    event.preventDefault()
    connect({
      incidentToken: incidentToken.trim(),
      approvalToken: approvalToken.trim(),
    })
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#080e1a] p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#101827] p-8">
        <div className="mb-7 flex items-center gap-3">
          <div className="rounded-xl bg-blue-600 p-3">
            <Activity size={28} />
          </div>
          <div>
            <h1 className="text-xl font-bold">AI SRE Platform</h1>
            <p className="text-xs text-slate-400">
              SRE & AgentOps Command Center
            </p>
          </div>
        </div>

        <form onSubmit={submit} className="space-y-5">
          <div>
            <label className="mb-2 block text-sm text-slate-300">
              Incident access token
            </label>
            <input
              type="password"
              autoComplete="off"
              required
              value={incidentToken}
              onChange={(event) => setIncidentToken(event.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm outline-none focus:border-blue-500"
              placeholder="Enter incident access token"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm text-slate-300">
              Approval token (optional)
            </label>
            <input
              type="password"
              autoComplete="off"
              value={approvalToken}
              onChange={(event) => setApprovalToken(event.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm outline-none focus:border-blue-500"
              placeholder="Required for remediation access"
            />
          </div>

          {error && (
            <p className="text-sm text-red-400">{error}</p>
          )}

          <button
            disabled={loading}
            className="w-full rounded-lg bg-blue-600 py-3 text-sm font-semibold hover:bg-blue-500"
          >
            {loading ? 'Connecting...' : 'Connect to platform'}
          </button>
        </form>

        <div className="mt-6 flex items-center gap-2 text-xs text-slate-500">
          <ShieldCheck size={16} />
          Credentials retained in session memory only
        </div>
      </div>
    </div>
  )
}
