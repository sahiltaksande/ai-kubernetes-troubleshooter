export function Panel({ title, children, subtitle }) {
  return (
    <section className="rounded-xl border border-slate-800 bg-[#101827] p-5">
      {title && (
        <div className="mb-5">
          <h2 className="font-semibold text-slate-100">{title}</h2>
          {subtitle && (
            <p className="mt-1 text-xs text-slate-400">{subtitle}</p>
          )}
        </div>
      )}
      {children}
    </section>
  )
}

export function MetricCard({ label, value, detail, icon: Icon }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-[#101827] p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm text-slate-400">{label}</span>
        {Icon && <Icon size={19} className="text-blue-400" />}
      </div>
      <div className="mt-4 text-3xl font-semibold tracking-tight">
        {value}
      </div>
      {detail && (
        <div className="mt-2 text-xs text-slate-500">{detail}</div>
      )}
    </div>
  )
}

export function StatusBadge({ status }) {
  const value = status || 'unknown'

  const colors = [
    'healthy', 'resolved', 'recovered',
    'completed', 'executed', 'approved',
  ].includes(value)
    ? 'bg-emerald-500/10 text-emerald-400'
    : [
        'failed', 'firing', 'rejected',
        'not_recovered', 'critical',
      ].includes(value)
      ? 'bg-red-500/10 text-red-400'
      : 'bg-amber-500/10 text-amber-400'

  return (
    <span className={`inline-flex rounded-md px-2.5 py-1 text-xs font-medium ${colors}`}>
      {value.replaceAll('_', ' ')}
    </span>
  )
}

export function EmptyState({ message = 'No records available' }) {
  return (
    <div className="py-12 text-center text-sm text-slate-500">
      {message}
    </div>
  )
}
