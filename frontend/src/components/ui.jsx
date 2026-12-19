import { dash } from '../format.js'

const STATUS_STYLES = {
  'Daxil oldu': 'bg-slate-100 text-slate-700 ring-slate-300',
  Yoxlamada: 'bg-amber-100 text-amber-800 ring-amber-300',
  'Yönləndirildi': 'bg-blue-100 text-blue-800 ring-blue-300',
  'İcrada': 'bg-violet-100 text-violet-800 ring-violet-300',
  'Bağlandı': 'bg-emerald-100 text-emerald-800 ring-emerald-300',
  'Rədd edildi': 'bg-zinc-200 text-zinc-600 ring-zinc-300 line-through decoration-zinc-400',
}

export const STATUS_COLORS = {
  'Daxil oldu': '#94a3b8',
  Yoxlamada: '#f59e0b',
  'Yönləndirildi': '#3b82f6',
  'İcrada': '#8b5cf6',
  'Bağlandı': '#10b981',
  'Rədd edildi': '#71717a',
}

export function StatusBadge({ status }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 ring-slate-300'
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cls}`}>
      {dash(status)}
    </span>
  )
}

export function OverdueBadge() {
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-700 ring-1 ring-inset ring-red-300">
      Gecikmiş
    </span>
  )
}

export function Confidence({ value }) {
  if (value === null || value === undefined || isNaN(Number(value))) return <span className="text-slate-400">—</span>
  const p = Math.max(0, Math.min(100, Math.round(Number(value) * 100)))
  const color = p < 50 ? 'bg-red-500' : p < 75 ? 'bg-amber-500' : 'bg-emerald-500'
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200">
        <div className={`h-full ${color}`} style={{ width: `${p}%` }} />
      </div>
      <span className="w-9 text-xs tabular-nums text-slate-600">{p}%</span>
    </div>
  )
}

export function Card({ title, children, className = '', actions }) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {title && (
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-700">{title}</h2>
          {actions}
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </div>
  )
}

export function Spinner({ className = 'h-5 w-5' }) {
  return (
    <svg className={`animate-spin text-blue-600 ${className}`} viewBox="0 0 24 24" fill="none">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
    </svg>
  )
}

export function Loading({ text = 'Yüklənir...' }) {
  return (
    <div className="flex items-center gap-3 py-10 text-sm text-slate-500">
      <Spinner /> {text}
    </div>
  )
}

export function ErrorBox({ message, onRetry }) {
  if (!message) return null
  return (
    <div className="flex items-center justify-between gap-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
      <span>{message}</span>
      {onRetry && (
        <button onClick={onRetry} className="rounded-md bg-white px-3 py-1 text-xs font-medium text-red-700 ring-1 ring-red-200 hover:bg-red-100">
          Yenidən cəhd et
        </button>
      )}
    </div>
  )
}

export function Field({ label, children }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children}</dd>
    </div>
  )
}

export const inputCls =
  'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20'

export const btnPrimary =
  'inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50'

export const btnSecondary =
  'inline-flex items-center justify-center gap-2 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm ring-1 ring-inset ring-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
