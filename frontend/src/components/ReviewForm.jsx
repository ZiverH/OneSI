import { useState } from 'react'
import { api } from '../api.js'
import { Spinner, btnPrimary, inputCls } from './ui.jsx'

const ROLES = ['icra üçün', 'məlumat üçün']

export default function ReviewForm({ doc, departments, onDone }) {
  const [deptId, setDeptId] = useState(String(doc.ai_department_id ?? doc.department_id ?? ''))
  const [comment, setComment] = useState('')
  const [co, setCo] = useState(() => Object.fromEntries((doc.co_departments || []).map((c) => [c.id, c.role])))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  function toggle(id) {
    setCo((prev) => {
      const next = { ...prev }
      if (!next[id]) next[id] = ROLES[0]
      else if (next[id] === ROLES[0]) next[id] = ROLES[1]
      else delete next[id]
      return next
    })
  }

  async function submit(e) {
    e.preventDefault()
    if (!deptId) {
      setError('Şöbə seçin')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const coList = Object.entries(co)
        .filter(([id]) => Number(id) !== Number(deptId))
        .map(([id, role]) => ({ department_id: Number(id), role }))
      const updated = await api.review(doc.id, deptId, comment.trim(), coList)
      onDone?.(updated)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  async function reject() {
    setBusy(true)
    setError(null)
    try {
      const updated = await api.setStatus(doc.id, 'Rədd edildi')
      onDone?.(updated)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  const changed = doc.ai_department_id != null && deptId && Number(deptId) !== doc.ai_department_id

  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_1fr_auto]">
        <select className={`${inputCls} w-full`} value={deptId} onChange={(e) => setDeptId(e.target.value)}>
          <option value="">— Əsas icraçı —</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name_az}
              {d.id === doc.ai_department_id ? ' (Sİ təklifi)' : ''}
            </option>
          ))}
        </select>
        <input
          className={`${inputCls} w-full`}
          placeholder="Şərh (məcburi deyil)"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
        <button type="submit" className={btnPrimary} disabled={busy}>
          {busy && <Spinner className="h-4 w-4 text-white" />}
          Təsdiq et
        </button>
      </div>
      <div>
        <p className="mb-1.5 text-xs text-slate-500">
          Həmicraçılar — klikləyin: <span className="text-blue-700">icra üçün</span> →{' '}
          <span className="text-slate-600">məlumat üçün</span> → sil
        </p>
        <div className="flex flex-wrap gap-1.5">
          {departments
            .filter((d) => d.id !== Number(deptId))
            .map((d) => {
              const role = co[d.id]
              const cls = !role
                ? 'border-slate-200 bg-white text-slate-500 hover:border-slate-300'
                : role === ROLES[0]
                  ? 'border-blue-300 bg-blue-50 text-blue-800'
                  : 'border-slate-300 bg-slate-100 text-slate-700'
              return (
                <button
                  type="button"
                  key={d.id}
                  onClick={() => toggle(d.id)}
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors ${cls}`}
                >
                  {role ? '✓ ' : '+ '}
                  {d.name_az}
                  {role && <span className="font-normal opacity-70"> · {role}</span>}
                </button>
              )
            })}
        </div>
      </div>
      {doc.status === 'Yoxlamada' && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={reject}
            disabled={busy}
            className="text-xs text-zinc-500 underline-offset-2 hover:text-red-600 hover:underline"
            title="Sənəd universitetə aid deyil və ya saxtadır — heç bir şöbəyə göndərilməyəcək"
          >
            Lazımsızdır — rədd et
          </button>
        </div>
      )}
      {changed && <p className="text-xs text-amber-700">Şöbə dəyişdirilir — düzəliş sistemdə qeydə alınacaq.</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
    </form>
  )
}
