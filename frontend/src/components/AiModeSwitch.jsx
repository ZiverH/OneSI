import { useEffect, useState } from 'react'
import { api } from '../api.js'

const OPTIONS = [
  { id: 'claude', label: 'API', hint: (s) => s.api_model },
  { id: 'local', label: 'Lokal', hint: (s) => `${s.local_model} · pulsuz, sənəd kompüterdən çıxmır` },
]

export default function AiModeSwitch() {
  const [st, setSt] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)

  useEffect(() => {
    api.aiMode().then(setSt).catch(() => setSt(null))
  }, [])

  async function pick(id) {
    if (!st || st.provider === id) return
    setBusy(true)
    setErr(null)
    try {
      setSt(await api.setAiMode(id))
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
    }
  }

  if (!st) return null
  const cur = OPTIONS.find((o) => o.id === st.provider) || OPTIONS[0]
  return (
    <div className="mx-3 mb-3 rounded-lg border border-slate-200 bg-white p-2.5">
      <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Sİ rejimi</div>
      <div className="grid grid-cols-2 gap-1 rounded-md bg-slate-100 p-0.5">
        {OPTIONS.map((o) => (
          <button
            key={o.id}
            type="button"
            disabled={busy}
            onClick={() => pick(o.id)}
            className={`rounded px-2 py-1 text-xs font-medium transition ${
              st.provider === o.id ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            } ${o.id === 'local' && !st.local_available ? 'opacity-50' : ''}`}
            title={o.id === 'local' && !st.local_available ? 'Ollama işləmir və ya model yüklənməyib' : o.hint(st)}
          >
            {o.label}
          </button>
        ))}
      </div>
      <div className="mt-1.5 text-[11px] leading-snug text-slate-500">{cur.hint(st)}</div>
      {err && <div className="mt-1 text-[11px] leading-snug text-red-600">{err}</div>}
    </div>
  )
}
