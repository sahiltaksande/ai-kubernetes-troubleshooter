import { useState } from 'react'
import { RefreshCw } from 'lucide-react'

import Sidebar from './components/Sidebar'
import Login from './components/Login'
import Overview from './pages/Overview'
import Incidents from './pages/Incidents'
import Remediation from './pages/Remediation'
import Recovery from './pages/Recovery'
import AgentOps from './pages/AgentOps'
import Evaluation from './pages/Evaluation'
import { Panel } from './components/UI'

import {
  getHealth,
  getIncidents,
  getRemediations,
} from './services/api'

export default function App() {
  const [credentials, setCredentials] = useState(null)
  const [page, setPage] = useState('Overview')
  const [incidents, setIncidents] = useState([])
  const [remediations, setRemediations] = useState([])
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function loadData(tokens) {
    setLoading(true)
    setError('')

    try {
      const [healthData, incidentData, remediationData] =
        await Promise.all([
          getHealth(),
          getIncidents(tokens.incidentToken),
          tokens.approvalToken
            ? getRemediations(tokens.approvalToken)
            : Promise.resolve([]),
        ])

      setHealth(healthData)
      setIncidents(incidentData)
      setRemediations(remediationData)
      setCredentials(tokens)
    } catch (err) {
      const status = err.response?.status

      setError(
        status === 401
          ? 'Invalid access credentials.'
          : 'Unable to retrieve platform data.'
      )
    } finally {
      setLoading(false)
    }
  }

  function logout() {
    setCredentials(null)
    setIncidents([])
    setRemediations([])
    setHealth(null)
    setError('')
    setPage('Overview')
  }

  if (!credentials) {
    return (
      <Login
        connect={loadData}
        loading={loading}
        error={error}
      />
    )
  }

  return (
    <div className="flex min-h-screen">
      <Sidebar
        page={page}
        setPage={setPage}
        logout={logout}
      />

      <main className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-800 bg-[#0c1422] px-5 py-4">
          <div className="flex items-center gap-2 text-sm">
            <span className={`h-2 w-2 rounded-full ${
              health?.status === 'healthy'
                ? 'bg-emerald-400'
                : 'bg-red-400'
            }`} />
            <span className="text-slate-400">
              {health?.status === 'healthy'
                ? 'Backend connected'
                : 'Backend unavailable'}
            </span>
          </div>

          <button
            disabled={loading}
            onClick={() => loadData(credentials)}
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs hover:bg-slate-800"
          >
            <RefreshCw
              size={14}
              className={loading ? 'animate-spin' : ''}
            />
            Refresh
          </button>
        </header>

        <div className="p-4 md:p-7">
          {error && (
            <div className="mb-5 rounded-lg border border-red-900 bg-red-950/40 p-3 text-sm text-red-400">
              {error}
            </div>
          )}

          {page === 'Overview' ? (
            <Overview
              incidents={incidents}
              remediations={remediations}
              canRemediate={Boolean(credentials.approvalToken)}
            />
          ) : page === 'Incidents' ? (
            <Incidents incidents={incidents} />
          ) : page === 'Remediation' ? (
            <Remediation
              incidents={incidents}
              remediations={remediations}
              token={credentials.approvalToken}
              refresh={() => loadData(credentials)}
            />
          ) : page === 'Recovery' ? (
            <Recovery
              remediations={remediations}
              canRemediate={Boolean(credentials.approvalToken)}
            />
          ) : page === 'AgentOps' ? (
            <AgentOps incidents={incidents} />
          ) : page === 'Evaluation' ? (
            <Evaluation />
          ) : (
            <Panel title={page}>
              <p className="text-sm text-slate-400">
                Module implementation pending.
              </p>
            </Panel>
          )}
        </div>
      </main>
    </div>
  )
}
