import { useCallback, useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { api } from './api.js'
import Upload from './pages/Upload.jsx'
import Documents from './pages/Documents.jsx'
import DocumentCard from './pages/DocumentCard.jsx'
import Review from './pages/Review.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Inbox from './pages/Inbox.jsx'
import ProfileSwitcher, { useCurrentUser } from './components/ProfileSwitcher.jsx'

const NAV = [
  { to: '/inbox', label: 'Mənim sənədlərim', icon: 'M20 13V7a2 2 0 00-2-2H6a2 2 0 00-2 2v6m16 0v4a2 2 0 01-2 2H6a2 2 0 01-2-2v-4m16 0h-4l-2 3h-4l-2-3H4', inbox: true },
  { to: '/', label: 'Yüklə', icon: 'M12 16V4m0 0l-4 4m4-4l4 4M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2' },
  { to: '/documents', label: 'Sənədlər', icon: 'M9 12h6m-6 4h6M7 3h7l5 5v11a2 2 0 01-2 2H7a2 2 0 01-2-2V5a2 2 0 012-2z' },
  { to: '/review', label: 'Yoxlama növbəsi', icon: 'M9 12l2 2 4-4m5 2a9 9 0 11-18 0 9 9 0 0118 0z', badge: true },
  { to: '/dashboard', label: 'İdarə paneli', icon: 'M4 19V9m6 10V5m6 14v-7m4 7H2' },
]

export default function App() {
  const [reviewCount, setReviewCount] = useState(null)
  const [inboxCount, setInboxCount] = useState(null)
  const user = useCurrentUser()
  const location = useLocation()

  const refreshCount = useCallback(() => {
    api
      .stats()
      .then((s) => setReviewCount(s?.by_status?.['Yoxlamada'] ?? 0))
      .catch(() => setReviewCount(null))
  }, [])

  useEffect(() => {
    refreshCount()
  }, [location.pathname, refreshCount])

  useEffect(() => {
    if (!user) return setInboxCount(null)
    api.inbox().then((d) => setInboxCount(d.items.length + d.new.length)).catch(() => setInboxCount(null))
  }, [user, location.pathname])

  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 flex w-64 flex-col border-r border-slate-200 bg-white">
        <div className="border-b border-slate-100 px-6 py-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-lg font-bold text-white">O</div>
            <span className="text-xl font-bold tracking-tight text-slate-900">OneSI</span>
          </div>
          <p className="mt-2 text-xs leading-snug text-slate-500">Sənədlərin süni intellektlə yönləndirilməsi</p>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive ? 'bg-blue-50 text-blue-700' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`
              }
            >
              <svg className="h-5 w-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
                <path strokeLinecap="round" strokeLinejoin="round" d={item.icon} />
              </svg>
              <span className="flex-1">{item.label}</span>
              {item.inbox && inboxCount > 0 && (
                <span className="rounded-full bg-blue-600 px-2 py-0.5 text-xs font-semibold text-white">{inboxCount}</span>
              )}
              {item.badge && reviewCount > 0 && (
                <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-semibold text-white">{reviewCount}</span>
              )}
            </NavLink>
          ))}
        </nav>
        <ProfileSwitcher />
        <div className="border-t border-slate-100 px-6 py-3 text-xs text-slate-400">BDU Hakaton · 2026</div>
      </aside>
      <main className="ml-64 flex-1 p-8">
        <div className="mx-auto max-w-7xl">
          <Routes>
            <Route path="/" element={<Upload onChange={refreshCount} />} />
            <Route path="/documents" element={<Documents />} />
            <Route path="/documents/:id" element={<DocumentCard onChange={refreshCount} />} />
            <Route path="/review" element={<Review onChange={refreshCount} />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/inbox" element={<Inbox />} />
            <Route path="*" element={<p className="text-slate-500">Səhifə tapılmadı</p>} />
          </Routes>
        </div>
      </main>
    </div>
  )
}
