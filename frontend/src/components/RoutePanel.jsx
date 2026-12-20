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

function Colleagues({ user, onPick }) {
  const [list, setList] = useState(null)
  if (!user.department) return null
  const open = () => list || api.users('', user.department.id).then(setList)
  return (
    <select value={user.id} onFocus={open} onMouseDown={open} onChange={(e) => onPick(list.find((u) => u.id === Number(e.target.value)))}
      className="max-w-[16rem] rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm font-medium text-slate-900" title="Eyni bölmədən başqa əməkdaş seçin">
      {(list || [user]).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
    </select>
  )
}

export default function RoutePanel({ docId, onChange }) {
  const user = useCurrentUser()
  const [data, setData] = useState(null)
  const [rows, setRows] = useState([]) // {user, purpose, checked, ai, why}
  const [comment, setComment] = useState('')
  const [other, setOther] = useState('')
  const [found, setFound] = useState([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)

  const load = useCallback(() => {
    if (!user) return
    api.route(docId).then((d) => {
      setData(d)
      const s = d.suggestion
      setRows([
        ...s.recipients.map((r) => ({ user: r.user, purpose: r.purpose, checked: true, ai: true, why: r.why })),
        ...s.employees.map((u) => ({ user: u, purpose: 'İcra üçün', checked: false, why: 'öz bölmənizin əməkdaşı' })),
      ])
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
  const update = (i, patch) => setRows((r) => r.map((x, j) => (j === i ? { ...x, ...patch } : x)))
  const add = (u) => {
    setOther('')
    setRows((r) => (r.some((x) => x.user.id === u.id) ? r.map((x) => (x.user.id === u.id ? { ...x, checked: true } : x))
      : [...r, { user: u, purpose: 'İcra üçün', checked: true }]))
  }
  const chosen = rows.filter((r) => r.checked)
  const allAi = chosen.length > 0 && chosen.every((r) => r.ai)
  async function send() {
    setBusy(true); setMsg(null)
    try {
      await api.forward(docId, chosen.map((r) => ({ user_id: r.user.id, purpose: r.purpose })), comment)
      setMsg('Göndərildi: ' + chosen.map((r) => r.user.full_name).join(', '))
      setComment('')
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
      {s.draft?.length > 0 && data.can_forward && (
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

      {data.can_forward ? (
        <div className="mt-4 space-y-2">
          <div className="text-sm font-semibold text-slate-600">Kimə göndərilsin</div>
          {rows.map((r, i) => (
            <div key={r.user.id + '-' + i} className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-100 px-3 py-2 hover:bg-slate-50">
              <input type="checkbox" className="h-4 w-4" checked={r.checked} onChange={() => update(i, { checked: !r.checked })} />
              {r.ai ? (
                <Colleagues user={r.user} onPick={(u) => u && update(i, { user: u, checked: true })} />
              ) : (
                <span className="text-sm font-medium text-slate-900">{r.user.full_name}</span>
              )}
              <span className="truncate text-sm text-slate-500">{r.user.unit_name}</span>
              <select value={r.purpose} onChange={(e) => update(i, { purpose: e.target.value })}
                className="ml-auto rounded-md border border-slate-300 px-2 py-1.5 text-sm">
                {PURPOSES.map((p) => <option key={p}>{p}</option>)}
              </select>
              {r.ai && <span className="rounded bg-blue-100 px-2 py-0.5 text-xs font-semibold text-blue-700">Sİ</span>}
            </div>
          ))}
          <input value={other} onChange={(e) => setOther(e.target.value)} placeholder="Başqa əməkdaş axtar..."
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm outline-none focus:border-blue-500" />
          {found.slice(0, 6).map((u) => (
            <button key={u.id} onClick={() => add(u)} className="block w-full rounded px-2 py-1 text-left text-sm hover:bg-blue-50">
              + {u.full_name} <span className="text-xs text-slate-500">{u.unit_name}</span>
            </button>
          ))}
          <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Qeyd (istəyə görə)"
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm" />
          <button onClick={send} disabled={busy || chosen.length === 0}
            className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">
            {busy ? 'Göndərilir...' : allAi ? 'Təsdiq et və göndər' : 'Göndər'}
          </button>
        </div>
      ) : (
        data.cannot_reason && <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-500">{data.cannot_reason}</p>
      )}
      {msg && <p className="mt-2 text-sm text-slate-600">{msg}</p>}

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
