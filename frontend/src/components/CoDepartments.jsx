const ROLE_CLS = {
  'icra üçün': 'border-blue-200 bg-blue-50 text-blue-800',
  'məlumat üçün': 'border-slate-200 bg-slate-50 text-slate-600',
}
const SOURCE_LABEL = { mətn: 'sənəddə yazılıb', Sİ: 'Sİ təklifi', operator: 'operator' }

export default function CoDepartments({ items, empty = '—' }) {
  if (!items?.length) return <span className="text-slate-400">{empty}</span>
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((c) => (
        <span
          key={c.id}
          title={[SOURCE_LABEL[c.source] || c.source, c.reason_az].filter(Boolean).join(' — ')}
          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${ROLE_CLS[c.role] || ROLE_CLS['məlumat üçün']}`}
        >
          {c.name_az}
          <span className="font-normal opacity-70">· {c.role}</span>
        </span>
      ))}
    </div>
  )
}
