import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Card } from './ui.jsx'
import { useCurrentUser } from './ProfileSwitcher.jsx'

const PURPOSES = ['Dərkənar layihəsinin təsdiqi üçün', 'İcra üçün', 'Məlumat üçün']
const pct = (v) => (v == null ? '—' : `${Math.round(v * 100)}%`)
const fmt = (s) => (s ? new Date(s).toLocaleString('az-AZ', { dateStyle: 'short', timeStyle: 'short' }) : '')

function ConfidenceRing({ value }) {
  const p = Math.round((value || 0) * 100)
  const color = p >= 75 ? '#059669' : p >= 50 ? '#d97706' : '#dc2626'
  return (
    <div className="relative h-20 w-20 shrink-0">
      <svg viewBox="0 0 36 36" className="h-20 w-20 -rotate-90">
        <circle cx="18" cy="18" r="15.9" fill="none" stroke="#e2e8f0" strokeWidth="3.2" />
        <circle cx="18" cy="18" r="15.9" fill="none" stroke={color} strokeWidth="3.2" strokeDasharray={`${p} 100`} strokeLinecap="round" />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-lg font-bold" style={{ color }}>{p}%</span>
        <span className="text-[9px] uppercase tracking-wide text-slate-400">əminlik</span>
      </div>
    </div>
  )
}

export default function RoutePanel({ docId, onChange }) {
  const user = useCurrentUser()
  const [data, setData] = useState(null)
  const [picked, setPicked] = useState([])
  const [purpose, setPurpose] = useState('İcra üçün')
  const [comment, setComment] = useState('')
  const [other, setOther] = useState('')
  const [found, setFound] = useState([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)

  const load = useCallback(() => {
    if (!user) return
    api.route(docId).then((d) => {
      setData(d)
      const r = d.suggestion.recipients
      setPicked(r.map((x) => x.user))
      setPurpose(r[0]?.purpose || 'İcra üçün')
    }).catch((e) => setMsg(e.message))
  }, [docId, user])

  useEffect(() => { setMsg(null); setComment(''); setOther(''); load() }, [load])
  useEffect(() => {
    if (!other.trim()) return setFound([])
    const t = setTimeout(() => api.users(other).then(setFound), 150)
    return () => clearTimeout(t)
  }, [other])

  if (!user) {
    return (
      <Card title="Yönləndirmə">
        <p className="text-sm text-slate-500">Sənədi göndərmək üçün soldan profil seçin (məs. Ləman Əliyeva, Məleykə Abbaszadə).</p>
      </Card>
    )
  }
  if (!data) return <Card title="Yönləndirmə"><p className="text-sm text-slate-400">Yüklənir...</p></Card>

  const s = data.suggestion
  const toggle = (u) => setPicked((p) => (p.some((x) => x.id === u.id) ? p.filter((x) => x.id !== u.id) : [...p, u]))
  async function send() {
    setBusy(true); setMsg(null)
    try {
      await api.forward(docId, picked.map((u) => u.id), purpose, comment)
      setMsg('Göndərildi: ' + picked.map((u) => u.full_name).join(', '))
      setComment(''); setOther('')
      load(); onChange?.()
    } catch (e) { setMsg(e.message) } finally { setBusy(false) }
  }
  async function finish() {
    setBusy(true)
    try { await api.done(data.my_assignment.id); load(); onChange?.() } catch (e) { setMsg(e.message) } finally { setBusy(false) }
  }

  return (
    <Card title="Yönləndirmə — Sİ təklifi">
      {s.department && (
        <div className="flex items-center gap-4 rounded-xl border border-blue-100 bg-blue-50/60 p-4">
          <ConfidenceRing value={s.confidence} />
          <div className="min-w-0">
            <div className="text-xs font-semibold uppercase tracking-wide text-blue-700">Sİ-nin seçdiyi bölmə</div>
            <div className="text-lg font-semibold text-slate-900">{s.department.name_az}</div>
            {s.reason_az && <p className="mt-1 text-sm text-slate-600">{s.reason_az}</p>}
            <div className="mt-1 flex flex-wrap gap-x-4 text-xs text-slate-500">
              {s.alternative && <span>2-ci variant: {s.alternative.department.name_az} ({pct(s.alternative.confidence)})</span>}
              {s.acceptance?.rate != null && (
                <span>Sİ təklifi {s.acceptance.decided} göndərişin {pct(s.acceptance.rate)}-də qəbul olunub</span>
              )}
            </div>
          </div>
        </div>
      )}
      {s.message && <p className="mt-3 text-sm font-medium text-slate-800">{s.message}</p>}
      {s.draft?.length > 0 && (
        <div className="mt-2 rounded-lg border border-dashed border-slate-300 p-3 text-sm">
          <div className="text-xs font-semibold text-slate-500">Dərkənar layihəsi (Sİ)</div>
          {s.draft.map((d) => <div key={d}>• {d}</div>)}
        </div>
      )}

      {data.my_assignment && (
        <div className="mt-3 flex items-center justify-between rounded-lg bg-amber-50 px-3 py-2 text-sm">
          <span>Sizə göndərilib: <b>{data.my_assignment.purpose}</b> — {data.my_assignment.from_user?.full_name}</span>
          <button onClick={finish} disabled={busy} className="rounded-md bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700">İcra edildi</button>
        </div>
      )}

      <div className="mt-4 space-y-2">
        <div className="text-xs font-semibold text-slate-500">Kimə göndərilsin</div>
        {[...s.recipients.map((r) => ({ ...r.user, why: r.why, ai: true })),
          ...s.employees.map((u) => ({ ...u, why: 'öz bölmənizin əməkdaşı' })),
          ...picked.filter((p) => !s.recipients.some((r) => r.user.id === p.id) && !s.employees.some((e) => e.id === p.id))]
          .map((u) => (
            <label key={u.id} className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1 hover:bg-slate-50">
              <input type="checkbox" checked={picked.some((x) => x.id === u.id)} onChange={() => toggle(u)} />
              <span className="text-sm text-slate-900">{u.full_name}</span>
              <span className="truncate text-xs text-slate-500">{u.unit_name}</span>
              {u.ai && <span className="ml-auto rounded bg-blue-100 px-1.5 text-[10px] font-semibold text-blue-700">Sİ</span>}
            </label>
          ))}
        <input value={other} onChange={(e) => setOther(e.target.value)} placeholder="Başqa əməkdaş axtar..."
          className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm outline-none focus:border-blue-500" />
        {found.slice(0, 6).map((u) => (
          <button key={u.id} onClick={() => { toggle(u); setOther('') }} className="block w-full rounded px-2 py-1 text-left text-sm hover:bg-blue-50">
            + {u.full_name} <span className="text-xs text-slate-500">{u.unit_name}</span>
          </button>
        ))}
        <div className="flex gap-2">
          <select value={purpose} onChange={(e) => setPurpose(e.target.value)} className="rounded-md border border-slate-300 px-2 py-1.5 text-sm">
            {PURPOSES.map((p) => <option key={p}>{p}</option>)}
          </select>
          <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Qeyd (istəyə görə)"
            className="flex-1 rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
        </div>
        <button onClick={send} disabled={busy || picked.length === 0}
          className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">
          {s.recipients.length > 0 && picked.every((p) => s.recipients.some((r) => r.user.id === p.id)) ? 'Təsdiq et və göndər' : 'Göndər'}
        </button>
        {msg && <p className="text-sm text-slate-600">{msg}</p>}
      </div>

      {data.chain.length > 0 && (
        <div className="mt-5 border-t border-slate-100 pt-3">
          <div className="mb-2 text-xs font-semibold text-slate-500">Hərəkət zənciri</div>
          <ol className="space-y-2">
            {data.chain.map((a) => (
              <li key={a.id} className="flex items-start gap-2 text-sm">
                <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${a.done_at ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                <div>
                  <b>{a.from_user?.full_name || 'Sistem'}</b> → <b>{a.to_user.full_name}</b>
                  <span className="text-slate-500"> · {a.purpose} · {fmt(a.at)}</span>
                  {a.followed_ai === true && <span className="ml-1 text-xs text-blue-600">✓ Sİ təklifi</span>}
                  {a.followed_ai === false && <span className="ml-1 text-xs text-amber-600">Sİ-dən fərqli</span>}
                  {a.comment && <div className="text-xs text-slate-500">{a.comment}</div>}
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </Card>
  )
}
