import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { getUser, setUser } from '../user.js'

export function useCurrentUser() {
  const [user, set] = useState(getUser())
  useEffect(() => {
    const h = () => set(getUser())
    window.addEventListener('onesi-user', h)
    return () => window.removeEventListener('onesi-user', h)
  }, [])
  return user
}

export default function ProfileSwitcher() {
  const user = useCurrentUser()
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [list, setList] = useState([])

  useEffect(() => {
    if (!open) return
    const t = setTimeout(() => api.users(q).then(setList).catch(() => setList([])), 150)
    return () => clearTimeout(t)
  }, [q, open])

  return (
    <div className="border-t border-slate-100 p-3">
      {user ? (
        <div className="rounded-lg bg-slate-50 px-3 py-2">
          <div className="text-sm font-semibold text-slate-900">{user.full_name}</div>
          <div className="text-xs text-slate-500">{user.role_az} · {user.unit_name}</div>
          <div className="mt-1 flex gap-3 text-xs">
            <button className="text-blue-600 hover:underline" onClick={() => setOpen(!open)}>Profili dəyiş</button>
            <button className="text-slate-500 hover:underline" onClick={() => setUser(null)}>Çıxış</button>
          </div>
        </div>
      ) : (
        <button onClick={() => setOpen(!open)} className="w-full rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700">
          Daxil ol (profil seç)
        </button>
      )}
      {open && (
        <div className="mt-2 rounded-lg border border-slate-200 bg-white p-2 shadow-sm">
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ad, soyad və ya bölmə..."
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm outline-none focus:border-blue-500" />
          <div className="mt-1 max-h-64 overflow-y-auto">
            {list.map((u) => (
              <button key={u.id} onClick={() => { setUser(u); setOpen(false); setQ('') }}
                className="block w-full rounded px-2 py-1.5 text-left hover:bg-blue-50">
                <div className="text-sm text-slate-900">{u.full_name}
                  {u.role !== 'employee' && <span className="ml-1 rounded bg-blue-100 px-1.5 text-[10px] font-semibold text-blue-700">{u.role_az}</span>}
                </div>
                <div className="truncate text-xs text-slate-500">{u.unit_name}</div>
              </button>
            ))}
            {list.length === 0 && <p className="px-2 py-2 text-xs text-slate-400">Tapılmadı</p>}
          </div>
        </div>
      )}
    </div>
  )
}
