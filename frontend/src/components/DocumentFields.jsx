import { dash, fmtDate, fmtAmount } from '../format.js'
import CoDepartments from './CoDepartments.jsx'
import { Confidence, Field, OverdueBadge, StatusBadge } from './ui.jsx'

export default function DocumentFields({ doc, showStatus = true }) {
  return (
    <div className="space-y-5">
      {showStatus && (
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge status={doc.status} />
          {doc.overdue && <OverdueBadge />}
          <div className="ml-auto flex items-center gap-2 text-xs text-slate-500">
            Əminlik <Confidence value={doc.confidence} />
          </div>
        </div>
      )}
      <dl className="grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2">
        <Field label="Əsas icraçı">
          <span className="font-medium">{dash(doc.department?.name_az)}</span>
        </Field>
        <Field label="Həmicraçılar">
          <CoDepartments items={doc.co_departments} empty="yoxdur" />
        </Field>
        <Field label="Sənədin növü">{dash(doc.doc_type)}</Field>
        <Field label="Göndərən">{dash(doc.sender)}</Field>
        <Field label="Nömrə">{dash(doc.doc_number)}</Field>
        <Field label="Tarix">{fmtDate(doc.doc_date)}</Field>
        <Field label="İcra müddəti">
          <span className={doc.overdue ? 'font-medium text-red-600' : ''}>{fmtDate(doc.deadline)}</span>
        </Field>
        <Field label="Məbləğ">{fmtAmount(doc.amount)}</Field>
        <Field label="Fayl">{dash(doc.original_name)}</Field>
        <Field label="Daxil olma forması">
          {doc.source || 'Yükləmə'}
          {doc.source_from && <span className="text-slate-500"> · {doc.source_from}</span>}
        </Field>
        <div className="sm:col-span-2">
          <Field label="Mövzu">{dash(doc.subject)}</Field>
        </div>
      </dl>
    </div>
  )
}

export function TextBlock({ title, text }) {
  return (
    <div>
      <h3 className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-400">{title}</h3>
      <p className="whitespace-pre-wrap rounded-lg bg-slate-50 px-3 py-2 text-sm leading-relaxed text-slate-700">{dash(text)}</p>
    </div>
  )
}
