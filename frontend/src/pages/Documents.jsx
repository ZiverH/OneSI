import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, STATUSES } from '../api.js'
import { dash, fmtDate } from '../format.js'
import { Confidence, ErrorBox, Loading, OverdueBadge, PageHeader, StatusBadge, inputCls } from '../components/ui.jsx'

export default function Documents() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') || ''
  const department_id = params.get('department_id') || ''
  const overdue = params.get('overdue') === 'true'

  const [docs, setDocs] = useState([])
  const [departments, setDepartments] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(() => {
    setLoading(true)
    setError(null)
    api
      .documents({ status, department_id, overdue: overdue ? 'true' : '' })
      .then((d) => setDocs(Array.isArray(d) ? d : []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [status, department_id, overdue])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    api.departments().then(setDepartments).catch(() => {})
  }, [])

  function setFilter(key, value) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next)
  }

  const rowCls = (d) =>
    d.status === 'Rədd edildi' ? 'bg-zinc-50 text-zinc-400 hover:bg-zinc-100' : d.overdue ? 'bg-red-50 hover:bg-red-100' : d.status === 'Yoxlamada' ? 'bg-amber-50 hover:bg-amber-100' : 'hover:bg-slate-50'

  return (
    <div>
      <PageHeader title="Sənədlər" subtitle={loading ? ' ' : `${docs.length} sənəd`} />

      <div className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <select className={`${inputCls} w-48`} value={status} onChange={(e) => setFilter('status', e.target.value)}>
          <option value="">Bütün statuslar</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <select className={`${inputCls} w-64`} value={department_id} onChange={(e) => setFilter('department_id', e.target.value)}>
          <option value="">Bütün şöbələr</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name_az}
            </option>
          ))}
        </select>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-slate-300 accent-red-600"
            checked={overdue}
            onChange={(e) => setFilter('overdue', e.target.checked ? 'true' : '')}
          />
          Yalnız gecikmişlər
        </label>
        {(status || department_id || overdue) && (
          <button className="ml-auto text-sm text-blue-600 hover:underline" onClick={() => setParams({})}>
            Filtrləri sıfırla
          </button>
        )}
      </div>

      {error ? (
        <ErrorBox message={error} onRetry={load} />
      ) : loading ? (
        <Loading />
      ) : docs.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white py-16 text-center text-sm text-slate-500">Sənəd tapılmadı</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Nömrə</th>
                <th className="px-4 py-3">Növ</th>
                <th className="px-4 py-3">Göndərən</th>
                <th className="px-4 py-3">Mövzu</th>
                <th className="px-4 py-3">Şöbə</th>
                <th className="px-4 py-3">Müddət</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Əminlik</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {docs.map((d) => (
                <tr key={d.id} onClick={() => navigate(`/documents/${d.id}`)} className={`cursor-pointer ${rowCls(d)}`}>
                  <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-900">{dash(d.doc_number)}</td>
                  <td className="whitespace-nowrap px-4 py-3">{dash(d.doc_type)}</td>
                  <td className="max-w-[12rem] truncate px-4 py-3" title={d.sender || ''}>
                    {d.source === 'E-poçt' && (
                      <span title={`E-poçt: ${d.source_from || ''}`} className="mr-1 text-blue-500">
                        ✉
                      </span>
                    )}
                    {dash(d.sender)}
                  </td>
                  <td className="max-w-[20rem] truncate px-4 py-3" title={d.subject || ''}>
                    {dash(d.subject || d.original_name)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {dash(d.department?.name_az)}
                    {d.co_departments?.length > 0 && (
                      <span
                        className="ml-1.5 rounded-full bg-blue-50 px-1.5 py-0.5 text-xs font-medium text-blue-700"
                        title={'Həmicraçılar: ' + d.co_departments.map((c) => `${c.name_az} (${c.role})`).join(', ')}
                      >
                        +{d.co_departments.length}
                      </span>
                    )}
                  </td>
                  <td className={`whitespace-nowrap px-4 py-3 ${d.overdue ? 'font-medium text-red-600' : ''}`}>{fmtDate(d.deadline)}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      <StatusBadge status={d.status} />
                      {d.overdue && <OverdueBadge />}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <Confidence value={d.confidence} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
