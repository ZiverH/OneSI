import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { Card, Confidence, ErrorBox, Loading, PageHeader, StatusBadge } from '../components/ui.jsx'
import { useCurrentUser } from '../components/ProfileSwitcher.jsx'

const fmt = (s) => (s ? new Date(s).toLocaleString('az-AZ', { dateStyle: 'short', timeStyle: 'short' }) : '')

function Row({ doc, extra }) {
  return (
    <Link to={`/documents/${doc.id}`} className={`flex items-center gap-4 rounded-lg border px-4 py-3 hover:border-blue-300 hover:bg-blue-50/40 ${doc.is_overdue ? 'border-red-200 bg-red-50/40' : 'border-slate-200 bg-white'}`}>
      <div className="min-w-0 flex-1">
        <div className="truncate font-medium text-slate-900">{doc.subject || doc.original_name}</div>
        <div className="truncate text-xs text-slate-500">{extra}</div>
      </div>
      <div className="hidden text-right text-xs text-slate-600 md:block">
        <div>{doc.department?.name_az || '—'}</div>
      </div>
      <Confidence value={doc.confidence} />
      <StatusBadge status={doc.status} />
    </Link>
  )
}

export default function Inbox() {
  const user = useCurrentUser()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => {
    if (!user) return
    setError(null)
    api.inbox().then(setData).catch((e) => setError(e.message))
  }, [user])
  useEffect(() => { setData(null); load() }, [load])

  if (!user) return <div><PageHeader title="Mənim sənədlərim" /><p className="text-slate-500">Soldan profil seçin.</p></div>
  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!data) return <Loading />

  return (
    <div>
      <PageHeader title="Mənim sənədlərim" subtitle={`${user.full_name} · ${user.unit_name}`}>
        <button onClick={load} className="text-sm text-blue-600 hover:underline">Yenilə</button>
      </PageHeader>
      <div className="space-y-6">
        <Card title={`Mənə göndərilənlər (${data.items.length})`}>
          <div className="space-y-2">
            {data.items.map(({ assignment: a, document: d }) => (
              <Row key={a.id} doc={d} extra={`${a.purpose} · ${a.from_user?.full_name || 'Sistem'} · ${fmt(a.at)}${a.comment ? ' · ' + a.comment : ''}`} />
            ))}
            {data.items.length === 0 && <p className="text-sm text-slate-400">Açıq tapşırıq yoxdur</p>}
          </div>
        </Card>
        {user.role === 'registrar' && (
          <Card title={`Yeni daxil olanlar — hələ göndərilməyib (${data.new.length})`}>
            <div className="space-y-2">
              {data.new.map((d) => <Row key={d.id} doc={d} extra={`${d.source || ''} · ${fmt(d.uploaded_at)}`} />)}
              {data.new.length === 0 && <p className="text-sm text-slate-400">Yeni sənəd yoxdur</p>}
            </div>
          </Card>
        )}
        {data.sent.length > 0 && (
          <Card title="Göndərdiklərim">
            <ul className="space-y-1 text-sm">
              {data.sent.map((a) => (
                <li key={a.id}><Link className="text-blue-700 hover:underline" to={`/documents/${a.document_id}`}>#{a.document_id}</Link> → {a.to_user.full_name} · {a.purpose} · {fmt(a.at)} {a.done_at && <span className="text-emerald-600">✓ icra edilib</span>}</li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  )
}
