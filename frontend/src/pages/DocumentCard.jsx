import { useCallback, useEffect, useState } from 'react'
import RoutePanel from '../components/RoutePanel.jsx'
import { Link, useParams } from 'react-router-dom'
import { api, fileUrl, STATUSES } from '../api.js'
import { dash, fmtDateTime } from '../format.js'
import DocumentFields, { TextBlock } from '../components/DocumentFields.jsx'
import ReviewForm from '../components/ReviewForm.jsx'
import ScoreBreakdown from '../components/ScoreBreakdown.jsx'
import { Card, ErrorBox, Loading, btnSecondary } from '../components/ui.jsx'

function Preview({ doc }) {
  const url = fileUrl(doc)
  const mime = doc.mime || ''
  if (doc.status === 'Rədd edildi' && doc.model_used === 'ilkin yoxlama') {
    return (
      <div className="rounded-lg border border-dashed border-zinc-300 bg-zinc-50 p-8 text-center text-sm text-zinc-600">
        <p className="font-medium">Fayl göstərilmir — ilkin yoxlamadan keçmədi</p>
        <p className="mt-1 text-zinc-500">{doc.ai_reason_az}</p>
        <a href={url} className="mt-3 inline-block text-xs text-blue-600 hover:underline" download>
          Faylı yüklə (ehtiyatla açın)
        </a>
      </div>
    )
  }
  if (mime === 'application/pdf') {
    return <iframe title="Sənəd" src={url} className="h-[75vh] w-full rounded-lg border border-slate-200" />
  }
  if (mime.startsWith('image/')) {
    return (
      <a href={url} target="_blank" rel="noreferrer">
        <img src={url} alt={doc.original_name || 'Sənəd'} className="max-h-[75vh] w-full rounded-lg border border-slate-200 object-contain" />
      </a>
    )
  }
  return (
    <div className="space-y-3">
      <div className="h-[65vh] overflow-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-700">
        {doc.text_preview || 'Mətn önizləməsi mövcud deyil'}
      </div>
      <a href={url} className={btnSecondary} download>
        Faylı yüklə
      </a>
    </div>
  )
}

export default function DocumentCard({ onChange }) {
  const { id } = useParams()
  const [doc, setDoc] = useState(null)
  const [departments, setDepartments] = useState([])
  const [error, setError] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [busyStatus, setBusyStatus] = useState(null)
  const [analyzing, setAnalyzing] = useState(false)

  const load = useCallback(() => {
    setError(null)
    api
      .document(id)
      .then(setDoc)
      .catch((e) => setError(e.message))
  }, [id])

  useEffect(() => {
    load()
    api.departments().then(setDepartments).catch(() => {})
  }, [load])

  async function changeStatus(status) {
    setBusyStatus(status)
    setActionError(null)
    try {
      await api.setStatus(doc.id, status)
      load()
      onChange?.()
    } catch (e) {
      setActionError(e.message)
    } finally {
      setBusyStatus(null)
    }
  }

  async function reanalyze() {
    setAnalyzing(true)
    setActionError(null)
    try {
      await api.analyze(doc.id)
      for (let i = 0; i < 60; i++) {
        await new Promise((r) => setTimeout(r, 2000))
        const fresh = await api.document(doc.id)
        if (fresh.status !== 'Daxil oldu') {
          setDoc(fresh)
          onChange?.()
          break
        }
      }
    } catch (e) {
      setActionError(e.message)
    } finally {
      setAnalyzing(false)
    }
  }

  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!doc) return <Loading />

  const history = Array.isArray(doc.history) ? [...doc.history].sort((a, b) => String(b.at).localeCompare(String(a.at))) : []

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/documents" className="text-sm text-blue-600 hover:underline">
            ← Sənədlər
          </Link>
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">{dash(doc.subject || doc.original_name)}</h1>
          <p className="mt-1 text-sm text-slate-500">
            {dash(doc.doc_number)} · daxil olub: {fmtDateTime(doc.uploaded_at)}
          </p>
        </div>
      </div>

      {doc.status === 'Daxil oldu' && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
          <span>Sənəd hələ süni intellekt tərəfindən təhlil olunmayıb və ya təhlil davam edir.</span>
          <button className={btnSecondary} disabled={analyzing} onClick={reanalyze}>
            {analyzing ? '...' : 'Təhlil et'}
          </button>
        </div>
      )}

      {doc.error && (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Sənəd yoxlamaya göndərildi: {doc.error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card title="Sənəd">
          <Preview doc={doc} />
        </Card>

        <div className="space-y-6">
          <RoutePanel docId={doc.id} onChange={() => { load(); onChange?.() }} />
          <Card title="Süni intellektin təhlili">
            <DocumentFields doc={doc} />
            {doc.ai_department && doc.ai_department_id !== doc.department_id && (
              <p className="mt-4 text-xs text-slate-500">
                Sİ təklifi: <span className="font-medium">{doc.ai_department.name_az}</span>
              </p>
            )}
            {doc.scoring && (
              <div className="mt-6">
                <ScoreBreakdown scoring={doc.scoring} />
              </div>
            )}
            <div className="mt-6 space-y-4">
              <TextBlock title="Süni intellektin izahı" text={doc.ai_reason_az} />
              <TextBlock title="Qısa məzmun" text={doc.summary_az} />
            </div>
            <p className="mt-4 text-xs text-slate-400">
              Model: {doc.model_used || '—'}
              {doc.latency_ms != null && ` · ${(doc.latency_ms / 1000).toFixed(1)} san`}
              {doc.input_tokens != null && ` · ${doc.input_tokens + (doc.output_tokens || 0)} token`}
              {doc.cost_usd != null && ` · xərc ${(doc.cost_usd * 100).toFixed(2)}¢`}
            </p>
          </Card>

          {(doc.status === 'Yoxlamada' || doc.status === 'Rədd edildi') && (
            <Card
              title={doc.status === 'Yoxlamada' ? 'Əl ilə yoxlama' : 'Səhvən rədd edilib? Şöbə seçib bərpa edin'}
              className={doc.status === 'Yoxlamada' ? 'ring-2 ring-amber-300' : 'ring-1 ring-zinc-300'}
            >
              <ReviewForm
                doc={doc}
                departments={departments}
                onDone={() => {
                  load()
                  onChange?.()
                }}
              />
            </Card>
          )}

          <Card title="Statusu dəyiş">
            <div className="flex flex-wrap gap-2">
              {STATUSES.map((s) => (
                <button
                  key={s}
                  className={`${btnSecondary} ${s === doc.status ? 'bg-blue-50 text-blue-700 ring-blue-300' : ''}`}
                  disabled={s === doc.status || busyStatus !== null}
                  onClick={() => changeStatus(s)}
                >
                  {busyStatus === s ? '...' : s}
                </button>
              ))}
            </div>
            {actionError && <p className="mt-3 text-sm text-red-600">{actionError}</p>}
          </Card>
        </div>
      </div>

      <Card title="Tarixçə" className="mt-6">
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">Tarixçə boşdur</p>
        ) : (
          <ol className="relative ml-2 border-l border-slate-200">
            {history.map((h) => (
              <li key={h.id ?? `${h.at}-${h.action}`} className="mb-5 ml-5 last:mb-0">
                <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border-2 border-white bg-blue-500" />
                <div className="flex flex-wrap items-baseline gap-x-3 text-sm">
                  <span className="font-medium text-slate-800">{dash(h.action)}</span>
                  <span className="text-xs text-slate-400">
                    {fmtDateTime(h.at)} · {dash(h.actor)}
                  </span>
                </div>
                {(h.old_value || h.new_value) && (
                  <p className="mt-0.5 text-sm text-slate-600">
                    {h.old_value && <span className="text-slate-400 line-through">{h.old_value}</span>}
                    {h.old_value && h.new_value && ' → '}
                    {h.new_value && <span>{h.new_value}</span>}
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  )
}
