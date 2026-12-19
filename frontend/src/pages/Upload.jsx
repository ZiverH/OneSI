import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import DocumentFields, { TextBlock } from '../components/DocumentFields.jsx'
import { Card, ErrorBox, PageHeader, Spinner, btnPrimary, btnSecondary } from '../components/ui.jsx'

const ACCEPT = '.pdf,.jpg,.jpeg,.png,.docx'
const EXT_OK = /\.(pdf|jpe?g|png|docx)$/i

export default function Upload({ onChange }) {
  const inputRef = useRef(null)
  const [drag, setDrag] = useState(false)
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  async function handleFile(f) {
    if (!f) return
    if (!EXT_OK.test(f.name)) {
      setError('Yalnız PDF, JPG, PNG və DOCX faylları qəbul olunur')
      return
    }
    setFile(f)
    setError(null)
    setResult(null)
    setLoading(true)
    try {
      const doc = await api.upload(f)
      setResult(doc)
      onChange?.()
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  function onDrop(e) {
    e.preventDefault()
    setDrag(false)
    if (loading) return
    handleFile(e.dataTransfer.files?.[0])
  }

  return (
    <div>
      <PageHeader title="Sənəd yüklə" subtitle="Daxil olan sənədi yükləyin — süni intellekt onun növünü, sahələrini və icraçı şöbəni müəyyən edəcək." />

      <div
        onDragOver={(e) => {
          e.preventDefault()
          if (!loading) setDrag(true)
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={onDrop}
        onClick={() => !loading && inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed bg-white px-6 py-14 text-center transition-colors ${
          drag ? 'border-blue-500 bg-blue-50' : 'border-slate-300 hover:border-blue-400 hover:bg-slate-50'
        } ${loading ? 'pointer-events-none opacity-70' : ''}`}
      >
        <input ref={inputRef} type="file" accept={ACCEPT} className="hidden" onChange={(e) => handleFile(e.target.files?.[0])} />
        {loading ? (
          <>
            <Spinner className="h-10 w-10" />
            <p className="mt-4 text-base font-medium text-slate-700">Süni intellekt sənədi təhlil edir...</p>
            <p className="mt-1 text-sm text-slate-500">{file?.name} · bu 10–40 saniyə çəkə bilər</p>
          </>
        ) : (
          <>
            <div className="flex h-14 w-14 items-center justify-center rounded-full bg-blue-50 text-blue-600">
              <svg className="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m0 0l-4 4m4-4l4 4M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
              </svg>
            </div>
            <p className="mt-4 text-base font-medium text-slate-700">Faylı bura sürüşdürün</p>
            <p className="mt-1 text-sm text-slate-500">və ya</p>
            <button type="button" className={`${btnPrimary} mt-3`}>
              Fayl seçin
            </button>
            <p className="mt-4 text-xs text-slate-400">PDF, JPG, PNG, DOCX — skan və foto da qəbul olunur</p>
          </>
        )}
      </div>

      {error && (
        <div className="mt-6">
          <ErrorBox message={error} />
        </div>
      )}

      {result && (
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
                <button className={btnSecondary} onClick={() => inputRef.current?.click()}>
                  Yeni sənəd
                </button>
                <Link to={`/documents/${result.id}`} className={btnPrimary}>
                  Sənəd kartına keç →
                </Link>
              </div>
            }
          >
            <DocumentFields doc={result} />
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
      )}
    </div>
  )
}
