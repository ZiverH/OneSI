import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import DocumentFields, { TextBlock } from '../components/DocumentFields.jsx'
import MailBox from '../components/MailBox.jsx'
import ScoreBreakdown from '../components/ScoreBreakdown.jsx'
import { Card, Confidence, ErrorBox, PageHeader, Spinner, StatusBadge, btnPrimary, btnSecondary } from '../components/ui.jsx'

const ACCEPT = '.pdf,.jpg,.jpeg,.png,.webp,.docx,.zip,.rar'
const EXT_OK = /\.(pdf|jpe?g|png|webp|docx|zip|rar)$/i
const ARCHIVE = /\.(zip|rar)$/i
const PENDING = 'Daxil oldu'
const SHOW_FILES = 8

function SingleResult({ result, onNew }) {
  return (
    <div className="mt-6 space-y-4">
      {result.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Sənəd yoxlamaya göndərildi: {result.error}
        </div>
      )}
      <Card
        title="Süni intellektin nəticəsi"
        actions={
          <div className="flex gap-2">
            <button className={btnSecondary} onClick={onNew}>
              Yeni sənəd
            </button>
            <Link to={`/documents/${result.id}`} className={btnPrimary}>
              Sənəd kartına keç →
            </Link>
          </div>
        }
      >
        <DocumentFields doc={result} />
        {result.scoring && (
          <div className="mt-6">
            <ScoreBreakdown scoring={result.scoring} />
          </div>
        )}
        <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
          <TextBlock title="İzah" text={result.ai_reason_az} />
          <TextBlock title="Qısa məzmun" text={result.summary_az} />
        </div>
        {(result.model_used || result.latency_ms != null) && (
          <p className="mt-4 text-xs text-slate-400">
            {result.model_used || '—'}
            {result.latency_ms != null && ` · ${(result.latency_ms / 1000).toFixed(1)} san`}
          </p>
        )}
      </Card>
    </div>
  )
}

function Skipped({ items }) {
  if (!items?.length) return null
  return (
    <details className="mt-4 text-sm text-slate-600">
      <summary className="cursor-pointer text-slate-500">Buraxılan fayllar: {items.length}</summary>
      <ul className="mt-2 space-y-1">
        {items.map((s, i) => (
          <li key={i} className="flex flex-wrap gap-x-2">
            <span className="break-all text-slate-700">{s.name}</span>
            <span className="text-slate-400">— {s.reason}</span>
          </li>
        ))}
      </ul>
    </details>
  )
}

function BatchConfirm({ batch, busy, onStart, onCancel }) {
  const more = batch.files.length - SHOW_FILES
  return (
    <Card title="Paket yükləmə" className="mt-6">
      {batch.count === 0 ? (
        <p className="text-sm text-slate-600">Təhlil üçün uyğun sənəd tapılmadı.</p>
      ) : (
        <>
          <p className="text-base text-slate-800">
            Tapıldı: <span className="font-semibold">{batch.count} sənəd</span>
          </p>
          <p className="mt-1 text-sm text-slate-500">
            Model: {batch.model} · təxmini xərc ≈ ${batch.est_cost_usd.toFixed(2)}
          </p>
          <ul className="mt-4 space-y-1 text-sm text-slate-700">
            {batch.files.slice(0, SHOW_FILES).map((f, i) => (
              <li key={i} className="break-all">
                • {f}
              </li>
            ))}
            {more > 0 && <li className="text-slate-400">və daha {more} sənəd</li>}
          </ul>
        </>
      )}
      <Skipped items={batch.skipped} />
      <div className="mt-6 flex gap-2">
        {batch.count > 0 && (
          <button className={btnPrimary} disabled={busy} onClick={onStart}>
            {busy ? <Spinner className="h-4 w-4 text-white" /> : null}
            Təhlilə başla
          </button>
        )}
        <button className={btnSecondary} disabled={busy} onClick={onCancel}>
          Ləğv et
        </button>
      </div>
    </Card>
  )
}

function BatchProgress({ docs, onNew }) {
  const done = docs.filter((d) => d.status !== PENDING).length
  const pct = docs.length ? Math.round((done / docs.length) * 100) : 0
  const finished = done === docs.length
  return (
    <Card
      title={finished ? 'Təhlil başa çatdı' : 'Süni intellekt sənədləri təhlil edir...'}
      className="mt-6"
      actions={
        finished && (
          <button className={btnSecondary} onClick={onNew}>
            Yeni yükləmə
          </button>
        )
      }
    >
      <div className="flex items-center gap-3">
        <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
          <div className="h-full bg-blue-600 transition-all" style={{ width: `${pct}%` }} />
        </div>
        <span className="text-sm tabular-nums text-slate-600">
          {done} / {docs.length}
        </span>
      </div>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-400">
              <th className="py-2 pr-4 font-medium">Fayl</th>
              <th className="py-2 pr-4 font-medium">Status</th>
              <th className="py-2 pr-4 font-medium">Şöbə</th>
              <th className="py-2 font-medium">Əminlik</th>
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id} className="border-b border-slate-50 last:border-0">
                <td className="py-2 pr-4">
                  <Link to={`/documents/${d.id}`} className="break-all text-blue-600 hover:underline">
                    {d.subject || d.original_name}
                  </Link>
                </td>
                <td className="py-2 pr-4">
                  {d.status === PENDING ? (
                    <span className="inline-flex items-center gap-2 text-slate-500">
                      <Spinner className="h-4 w-4" /> təhlil olunur
                    </span>
                  ) : (
                    <StatusBadge status={d.status} />
                  )}
                </td>
                <td className="py-2 pr-4 text-slate-700">{d.department?.name_az || '—'}</td>
                <td className="py-2">{d.status === PENDING ? '—' : <Confidence value={d.confidence} />}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export default function Upload({ onChange }) {
  const inputRef = useRef(null)
  const [drag, setDrag] = useState(false)
  const [label, setLabel] = useState('')
  const [single, setSingle] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [batch, setBatch] = useState(null)
  const [starting, setStarting] = useState(false)
  const [jobs, setJobs] = useState(null)

  const pendingIds = jobs?.filter((d) => d.status === PENDING).map((d) => d.id) ?? []
  const pendingKey = pendingIds.join(',')

  useEffect(() => {
    if (!pendingKey) return
    const t = setTimeout(async () => {
      try {
        const fresh = await api.documents({ ids: pendingKey })
        const byId = Object.fromEntries(fresh.map((d) => [d.id, d]))
        setJobs((prev) => prev.map((d) => byId[d.id] || d))
        if (fresh.some((d) => d.status !== PENDING)) onChange?.()
      } catch {
        /* retry on next tick */
      }
    }, 2000)
    return () => clearTimeout(t)
  }, [pendingKey, jobs, onChange])

  function reset() {
    setError(null)
    setResult(null)
    setBatch(null)
    setJobs(null)
  }

  function pickNew() {
    reset()
    inputRef.current?.click()
  }

  async function handleFiles(list) {
    const files = Array.from(list || [])
    if (!files.length) return
    const bad = files.filter((f) => !EXT_OK.test(f.name))
    if (bad.length === files.length) {
      setError('Yalnız PDF, JPG, PNG, DOCX, ZIP və RAR faylları qəbul olunur')
      return
    }
    reset()
    setLoading(true)
    try {
      const isSingle = files.length === 1 && !ARCHIVE.test(files[0].name)
      setSingle(isSingle)
      if (isSingle) {
        setLabel(files[0].name)
        setResult(await api.upload(files[0]))
        onChange?.()
      } else {
        setLabel(files.length === 1 ? files[0].name : `${files.length} fayl`)
        setBatch(await api.batchPrepare(files))
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  async function startBatch() {
    setStarting(true)
    setError(null)
    try {
      const docs = await api.batchStart(batch.batch_id)
      setBatch(null)
      setJobs(docs)
      onChange?.()
    } catch (e) {
      setError(e.message)
    } finally {
      setStarting(false)
    }
  }

  async function cancelBatch() {
    if (batch?.batch_id) api.batchCancel(batch.batch_id).catch(() => {})
    reset()
  }

  const busy = loading || starting || (jobs && pendingIds.length > 0)
  const blocked = loading || starting || !!batch || (jobs && pendingIds.length > 0)

  return (
    <div>
      <PageHeader
        title="Sənəd yüklə"
        subtitle="Bir və ya bir neçə sənəd, həmçinin ZIP/RAR arxivi yükləyin — süni intellekt hər sənədin növünü, sahələrini və icraçı şöbəni müəyyən edəcək."
      />

      <div
        onDragOver={(e) => {
          e.preventDefault()
          if (!blocked) setDrag(true)
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDrag(false)
          if (!blocked) handleFiles(e.dataTransfer.files)
        }}
        onClick={() => !blocked && inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed bg-white px-6 py-14 text-center transition-colors ${
          drag ? 'border-blue-500 bg-blue-50' : 'border-slate-300 hover:border-blue-400 hover:bg-slate-50'
        } ${blocked ? 'pointer-events-none opacity-70' : ''}`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPT}
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        {loading ? (
          <>
            <Spinner className="h-10 w-10" />
            <p className="mt-4 text-base font-medium text-slate-700">
              {single ? 'Süni intellekt sənədi təhlil edir...' : 'Fayllar hazırlanır...'}
            </p>
            <p className="mt-1 text-sm text-slate-500">{label}</p>
          </>
        ) : (
          <>
            <div className="flex h-14 w-14 items-center justify-center rounded-full bg-blue-50 text-blue-600">
              <svg className="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m0 0l-4 4m4-4l4 4M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
              </svg>
            </div>
            <p className="mt-4 text-base font-medium text-slate-700">Faylları bura sürüşdürün</p>
            <p className="mt-1 text-sm text-slate-500">və ya</p>
            <button type="button" className={`${btnPrimary} mt-3`} disabled={busy}>
              Fayl seçin
            </button>
            <p className="mt-4 text-xs text-slate-400">PDF, JPG, PNG, DOCX, ZIP, RAR — bir neçə faylı birdən seçmək olar</p>
          </>
        )}
      </div>

      <MailBox
        onDocuments={async (ids) => {
          reset()
          try {
            setJobs(await api.documents({ ids: ids.join(',') }))
          } catch (e) {
            setError(e.message)
          }
          onChange?.()
        }}
      />

      {error && (
        <div className="mt-6">
          <ErrorBox message={error} />
        </div>
      )}

      {result && <SingleResult result={result} onNew={pickNew} />}
      {batch && <BatchConfirm batch={batch} busy={starting} onStart={startBatch} onCancel={cancelBatch} />}
      {jobs && <BatchProgress docs={jobs} onNew={pickNew} />}
    </div>
  )
}
