import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { dash, fmtDateTime } from '../format.js'
import CoDepartments from '../components/CoDepartments.jsx'
import ReviewForm from '../components/ReviewForm.jsx'
import { Card, Confidence, ErrorBox, Loading, PageHeader } from '../components/ui.jsx'

export default function Review({ onChange }) {
  const [docs, setDocs] = useState(null)
  const [departments, setDepartments] = useState([])
  const [error, setError] = useState(null)

  const load = useCallback(() => {
    setError(null)
    api
      .documents({ status: 'Yoxlamada' })
      .then((d) => setDocs(Array.isArray(d) ? d : []))
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    load()
    api.departments().then(setDepartments).catch(() => {})
  }, [load])

  function done(id) {
    setDocs((prev) => prev.filter((d) => d.id !== id))
    onChange?.()
  }

  return (
    <div>
      <PageHeader
        title="Yoxlama növbəsi"
        subtitle="Süni intellektin az əmin olduğu sənədlər — şöbəni təsdiqləyin və ya dəyişin."
      />
      {error ? (
        <ErrorBox message={error} onRetry={load} />
      ) : docs === null ? (
        <Loading />
      ) : docs.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white py-16 text-center">
          <p className="text-base font-medium text-slate-700">Yoxlama növbəsi boşdur</p>
          <p className="mt-1 text-sm text-slate-500">Bütün sənədlər yönləndirilib.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {docs.map((d) => (
            <Card key={d.id} className="border-l-4 border-l-amber-400">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <Link to={`/documents/${d.id}`} className="text-base font-semibold text-slate-900 hover:text-blue-700">
                    {dash(d.subject)}
                  </Link>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {dash(d.original_name)} · {dash(d.doc_type)} · {dash(d.sender)} · {fmtDateTime(d.uploaded_at)}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-400">Sİ təklifi</p>
                  <p className="text-sm font-medium text-slate-800">{dash(d.ai_department?.name_az)}</p>
                  {d.co_departments?.length > 0 && (
                    <div className="mt-1">
                      <CoDepartments items={d.co_departments} />
                    </div>
                  )}
                  <div className="mt-1 flex justify-end">
                    <Confidence value={d.confidence} />
                  </div>
                </div>
              </div>
              {d.error && <p className="mt-3 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-800">{d.error}</p>}
              <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">{dash(d.ai_reason_az)}</p>
              <div className="mt-4">
                <ReviewForm doc={d} departments={departments} onDone={() => done(d.id)} />
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
