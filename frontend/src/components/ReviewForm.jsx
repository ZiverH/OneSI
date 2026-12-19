import { useState } from 'react'
import { api } from '../api.js'
import { Spinner, btnPrimary, inputCls } from './ui.jsx'

export default function ReviewForm({ doc, departments, onDone }) {
  const [deptId, setDeptId] = useState(String(doc.ai_department_id ?? doc.department_id ?? ''))
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function submit(e) {
    e.preventDefault()
    if (!deptId) {
      setError('Şöbə seçin')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const updated = await api.review(doc.id, deptId, comment.trim())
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
          <option value="">— Şöbə seçin —</option>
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
      {changed && <p className="text-xs text-amber-700">Şöbə dəyişdirilir — düzəliş sistemdə qeydə alınacaq.</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
    </form>
  )
}
