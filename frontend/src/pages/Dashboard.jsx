import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from 'recharts'
import { api, STATUSES } from '../api.js'
import { pct } from '../format.js'
import { Card, ErrorBox, Loading, PageHeader, STATUS_COLORS } from '../components/ui.jsx'

function Kpi({ label, value, tone = 'text-slate-900', to }) {
  const body = (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-3xl font-semibold tabular-nums ${tone}`}>{value}</p>
    </div>
  )
  return to ? <Link to={to}>{body}</Link> : body
}

function Effect({ value, label, note }) {
  return (
    <div className="rounded-xl bg-white/10 p-4">
      <p className="text-3xl font-bold tabular-nums">{value}</p>
      <p className="mt-1 text-sm font-medium text-blue-50">{label}</p>
      {note && <p className="mt-0.5 text-xs text-blue-200">{note}</p>}
    </div>
  )
}

function Impact({ s }) {
  const m = s.impact
  if (!m || !m.analysed) return null
  return (
    <div className="mb-6 rounded-2xl bg-gradient-to-br from-blue-700 to-blue-900 p-6 text-white shadow-md">
      <h2 className="text-lg font-semibold">Universitet üçün effekt</h2>
      <p className="text-sm text-blue-200">Sistemin real iş göstəriciləri — bazadan canlı hesablanır</p>
      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Effect value={m.analysed} label="Sİ ilə təhlil edilmiş sənəd" note={s.rejected ? `+${s.rejected} lazımsız sənəd süzüldü` : null} />
        <Effect value={m.avg_seconds != null ? `${m.avg_seconds} san` : '—'} label="Bir sənədin təhlili" note="oxu, sahələr, bölmə, xülasə" />
        <Effect value={s.cost_per_doc != null ? `${(s.cost_per_doc * 100).toFixed(2)}¢` : '—'} label="Bir sənədin qiyməti"
          note={s.cost_total != null ? `cəmi $${s.cost_total.toFixed(2)}` : null} />
        <Effect value={pct(m.auto_share)} label="Avtomatik yönləndirildi" note={`${m.auto_count} sənəd, əminlik ≥ ${Math.round(m.threshold * 100)}%`} />
        <Effect value={m.ai_accepted != null ? pct(m.ai_accepted) : pct(m.dept_kept)} label="Əməkdaşlar Sİ ilə razılaşdı"
          note={m.ai_accepted != null ? `${m.ai_decisions} göndərişdən` : `${m.corrections} düzəliş`} />
      </div>
    </div>
  )
}

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [error, setError] = useState(null)

  const load = useCallback(() => {
    setError(null)
    api
      .stats()
      .then(setStats)
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    load()
  }, [load])

  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!stats) return <Loading />

  const byDept = (stats.by_department || [])
    .map((d) => ({ name: d.name_az || d.code, count: d.count || 0 }))
    .sort((a, b) => b.count - a.count)
  const byStatus = STATUSES.map((s) => ({ name: s, value: stats.by_status?.[s] || 0 }))
  const hasStatus = byStatus.some((s) => s.value > 0)

  return (
    <div>
      <PageHeader title="İdarə paneli" subtitle="Sənəd axınının ümumi vəziyyəti">
        <button onClick={load} className="text-sm text-blue-600 hover:underline">
          Yenilə
        </button>
      </PageHeader>

      <Impact s={stats} />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 xl:grid-cols-4">
        <Kpi label="Cəmi sənəd" value={stats.total ?? 0} to="/documents" />
        <Kpi label="Gecikmiş" value={stats.overdue ?? 0} tone={stats.overdue ? 'text-red-600' : 'text-slate-900'} to="/documents?overdue=true" />
        <Kpi label="Orta əminlik" value={pct(stats.avg_confidence)} />
        <Kpi label="Yoxlamada olanların payı" value={pct(stats.review_share)} tone="text-amber-600" to="/review" />
        <Kpi label="Bir neçə şöbəyə" value={stats.multi_department ?? 0} tone="text-blue-700" />
        <Kpi
          label={`Sİ xərci / sənəd${stats.cost_docs ? ` (${stats.cost_docs} sənəd)` : ''}`}
          value={stats.cost_per_doc != null ? `${(stats.cost_per_doc * 100).toFixed(2)}¢` : '—'}
          tone="text-emerald-700"
        />
        <Kpi label="Rədd edilmiş (lazımsız)" value={stats.rejected ?? 0} tone="text-zinc-500" to={'/documents?status=' + encodeURIComponent('Rədd edildi')} />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-5">
        <Card title="Şöbələr üzrə sənədlər" className="xl:col-span-3">
          {byDept.length === 0 ? (
            <p className="py-10 text-center text-sm text-slate-500">Məlumat yoxdur</p>
          ) : (
            <ResponsiveContainer width="100%" height={Math.max(340, byDept.length * 26)}>
              <BarChart data={byDept} layout="vertical" margin={{ left: 10, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis type="category" dataKey="name" width={240} interval={0} tick={{ fontSize: 11, fill: '#334155' }} />
                <Tooltip formatter={(v) => [v, 'Sənəd']} cursor={{ fill: '#f1f5f9' }} />
                <Bar dataKey="count" fill="#2563eb" radius={[0, 4, 4, 0]} barSize={16} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card title="Statuslar üzrə" className="xl:col-span-2">
          {!hasStatus ? (
            <p className="py-10 text-center text-sm text-slate-500">Məlumat yoxdur</p>
          ) : (
            <ResponsiveContainer width="100%" height={340}>
              <PieChart>
                <Pie data={byStatus.filter((s) => s.value > 0)} dataKey="value" nameKey="name" innerRadius={60} outerRadius={110} paddingAngle={2}>
                  {byStatus
                    .filter((s) => s.value > 0)
                    .map((s) => (
                      <Cell key={s.name} fill={STATUS_COLORS[s.name]} />
                    ))}
                </Pie>
                <Tooltip formatter={(v, n) => [v, n]} />
                <Legend verticalAlign="bottom" iconType="circle" wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>
    </div>
  )
}
