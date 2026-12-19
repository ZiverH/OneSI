import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { fmtDateTime } from '../format.js'
import { Spinner, btnSecondary } from './ui.jsx'

export default function MailBox({ onDocuments }) {
  const [st, setSt] = useState(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)

  const load = useCallback(async () => {
    try {
      setSt(await api.mailStatus())
    } catch {
      setSt(null)
    }
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 30000)
    return () => clearInterval(t)
  }, [load])

  async function poll() {
    setBusy(true)
    setErr(null)
    setMsg(null)
    try {
      const r = await api.mailPoll()
      if (r.busy) {
        setMsg('Poçt artıq yoxlanılır, bir az gözləyin')
      } else {
        const ids = r.letters.flatMap((l) => l.doc_ids)
        setMsg(
          r.messages
            ? `${r.messages} yeni məktub, ${ids.length} sənəd${r.remaining ? ` (növbədə daha ${r.remaining} məktub)` : ''}`
            : 'Yeni məktub yoxdur',
        )
        if (ids.length) onDocuments?.(ids)
      }
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
      load()
    }
  }

  if (!st) return null
  return (
    <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-slate-200 bg-white px-5 py-3">
      <div className="flex h-9 w-9 items-center justify-center rounded-full bg-blue-50 text-blue-600">
        <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
          <path strokeLinecap="round" strokeLinejoin="round" d="M3 7l9 6 9-6M5 5h14a2 2 0 012 2v10a2 2 0 01-2 2H5a2 2 0 01-2-2V7a2 2 0 012-2z" />
        </svg>
      </div>
      <div className="min-w-0 flex-1 text-sm">
        <p className="font-medium text-slate-700">E-poçt qutusu</p>
        {st.configured ? (
          <p className="text-xs text-slate-500">
            {st.user} · {st.auto ? `hər ${st.interval_seconds} saniyədən bir avtomatik yoxlanılır` : 'avtomatik yoxlama söndürülüb'}
            {st.last_poll_at && ` · son yoxlama ${fmtDateTime(st.last_poll_at)}`}
            {!st.auto_analyze && ' · təhlil əl ilə'}
          </p>
        ) : (
          <p className="text-xs text-slate-500">Qoşulmayıb — .env faylında IMAP_HOST, IMAP_USER, IMAP_PASSWORD doldurun</p>
        )}
        {(err || st.last_error) && <p className="text-xs text-red-600">{err || `Xəta: ${st.last_error}`}</p>}
        {msg && <p className="text-xs text-emerald-700">{msg}</p>}
      </div>
      {st.configured && (
        <button className={btnSecondary} onClick={poll} disabled={busy}>
          {busy ? <Spinner className="h-4 w-4" /> : 'Poçtu indi yoxla'}
        </button>
      )}
    </div>
  )
}
