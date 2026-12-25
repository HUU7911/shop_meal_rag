import { Navigate, Outlet, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import { Spinner } from '@heroui/react'
import { useAuth } from '../context/AuthContext'
import { AppShell } from './AppShell'

export function RequireAuth() {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[var(--background)] text-[var(--muted)]" role="status">
        <Spinner size="lg" color="accent" />
        <span className="text-sm font-medium">Đang tải không gian làm việc…</span>
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return location.pathname === '/admin' || location.pathname.startsWith('/admin/') ? <Outlet /> : <AppShell />
}

export function RequireAdmin({ children }: { children: ReactNode }) {
  const { isAdmin } = useAuth()
  if (!isAdmin) return <Navigate to="/chat" replace />
  return <>{children}</>
}
