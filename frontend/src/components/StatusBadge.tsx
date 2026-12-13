import type { ServiceStatus } from '../types/health'

const statusStyles: Record<ServiceStatus, string> = {
  UP: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  DOWN: 'border-red-500/30 bg-red-500/10 text-red-300',
  UNKNOWN: 'border-slate-600/50 bg-slate-700/30 text-slate-300',
}

interface StatusBadgeProps {
  status: ServiceStatus
}

function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${statusStyles[status]}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {status}
    </span>
  )
}

export default StatusBadge
