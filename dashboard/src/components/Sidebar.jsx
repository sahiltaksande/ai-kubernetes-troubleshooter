import {
  Activity,
  LayoutDashboard,
  AlertTriangle,
  ShieldCheck,
  Brain,
  ClipboardCheck,
  History,
  LogOut,
} from 'lucide-react'

const navigation = [
  { name: 'Overview', icon: LayoutDashboard },
  { name: 'Incidents', icon: AlertTriangle },
  { name: 'Remediation', icon: ShieldCheck },
  { name: 'AgentOps', icon: Brain },
  { name: 'Evaluation', icon: ClipboardCheck },
  { name: 'Recovery', icon: History },
]

export default function Sidebar({ page, setPage, logout }) {
  return (
    <aside className="flex w-16 shrink-0 flex-col border-r border-slate-800 bg-[#0c1422] md:w-64">
      <div className="flex items-center gap-3 border-b border-slate-800 p-4 md:p-6">
        <div className="rounded-lg bg-blue-600 p-2">
          <Activity size={22} />
        </div>
        <div className="hidden md:block">
          <div className="font-bold">AI SRE Platform</div>
          <div className="text-xs text-slate-500">
            Reliability Engineering
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-1 p-2 md:p-3">
        <p className="hidden px-3 py-4 text-[10px] font-semibold tracking-widest text-slate-500 md:block">
          WORKSPACE
        </p>

        {navigation.map(({ name, icon: Icon }) => (
          <button
            key={name}
            title={name}
            onClick={() => setPage(name)}
            className={`flex w-full items-center gap-3 rounded-lg p-3 text-sm transition ${
              page === name
                ? 'bg-blue-500/15 text-blue-400'
                : 'text-slate-400 hover:bg-slate-800 hover:text-white'
            }`}
          >
            <Icon size={19} />
            <span className="hidden md:inline">{name}</span>
          </button>
        ))}
      </nav>

      <div className="border-t border-slate-800 p-3">
        <button
          onClick={logout}
          title="Disconnect"
          className="flex w-full items-center gap-3 rounded-lg p-3 text-sm text-slate-400 hover:bg-slate-800"
        >
          <LogOut size={18} />
          <span className="hidden md:inline">Disconnect</span>
        </button>
      </div>
    </aside>
  )
}
