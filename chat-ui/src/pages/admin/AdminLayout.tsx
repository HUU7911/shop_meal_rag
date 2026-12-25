import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { Avatar, Button } from '@heroui/react'
import { BookOpen, Database, FlaskConical, LayoutDashboard, LogOut, MessageSquareText, Moon, Sun, Users, Shield, KeyRound, ArrowLeft, Store } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { useTheme } from '../../context/ThemeContext'
import { displayName } from '../../lib/format'

const menu = [
  { to: '/admin/dashboard', label: 'Tổng quan', icon: LayoutDashboard },
  { to: '/admin/users', label: 'Người dùng', icon: Users },
  { to: '/admin/roles', label: 'Vai trò', icon: Shield },
  { to: '/admin/permissions', label: 'Phân quyền', icon: KeyRound },
  { to: '/admin/feedback', label: 'Phản hồi & đánh giá', icon: MessageSquareText },
  { to: '/admin/ingestion', label: 'Dữ liệu & lập chỉ mục', icon: Database },
  { to: '/admin/rag-test', label: 'Kiểm thử RAG', icon: FlaskConical },
  { to: '/admin/faq', label: 'Quản lý FAQ', icon: BookOpen },
]
const pageNames: Record<string, string> = {
  dashboard: 'Tổng quan', users: 'Người dùng', roles: 'Vai trò', permissions: 'Phân quyền',
  feedback: 'Phản hồi & đánh giá', ingestion: 'Dữ liệu & lập chỉ mục', 'rag-test': 'Kiểm thử RAG', faq: 'Quản lý FAQ',
}

export function AdminLayout() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const active = pathname.split('/')[2] || 'dashboard'
  const name = user ? displayName(user) : 'Quản trị viên'
  const navClass = ({ isActive }: { isActive: boolean }) =>
    `flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium no-underline transition-colors ${isActive ? 'bg-[var(--admin-selected)] text-[var(--admin-accent)]' : 'text-[var(--muted)] hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]'}`

  return (
    <div className="admin-area flex h-dvh w-full overflow-hidden bg-[var(--admin-background)] text-[var(--foreground)]">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)] lg:flex">
        <div className="flex h-20 items-center gap-3 border-b border-[var(--border)] px-6">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-[var(--admin-selected)] text-[var(--admin-accent)]"><Store size={20} /></span>
          <div><p className="text-sm font-bold">Shop Meal</p><p className="mt-0.5 text-xs text-[var(--muted)]">Trang quản trị</p></div>
        </div>
        <div className="px-6 pb-2 pt-7 text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">Quản lý</div>
        <nav aria-label="Menu quản trị" className="min-h-0 flex-1 space-y-1 overflow-y-auto px-3 pb-4">
          {menu.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} className={navClass}><Icon size={18} /><span>{label}</span></NavLink>)}
        </nav>
        <div className="flex items-center gap-3 border-t border-[var(--border)] p-4">
          <Avatar size="sm" color="accent" variant="soft"><Avatar.Fallback>{name.charAt(0).toUpperCase()}</Avatar.Fallback></Avatar>
          <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{name}</p><p className="truncate text-xs text-[var(--muted)]">@{user?.username}</p></div>
          <Button isIconOnly size="sm" variant="ghost" aria-label="Đăng xuất" onPress={() => void logout().then(() => navigate('/login'))}><LogOut size={17} /></Button>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-20 shrink-0 items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface)] px-4 sm:px-8">
          <div className="min-w-0"><p className="text-xs font-medium text-[var(--muted)]">Shop Meal / Quản trị</p><p className="mt-1 truncate text-lg font-semibold">{pageNames[active] ?? 'Quản trị'}</p></div>
          <div className="flex shrink-0 items-center gap-2">
            <Button isIconOnly size="sm" variant="ghost" aria-label="Đổi giao diện sáng tối" onPress={toggleTheme}>{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</Button>
            <Button size="sm" variant="secondary" onPress={() => navigate('/chat')}><ArrowLeft size={16} /><span className="hidden sm:inline">Trở về chat</span><span className="sm:hidden">Chat</span></Button>
          </div>
        </header>
        <nav aria-label="Menu quản trị" className="flex shrink-0 gap-1 overflow-x-auto border-b border-[var(--border)] bg-[var(--surface)] p-2 lg:hidden">
          {menu.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} className={navClass}><Icon size={16} /><span className="whitespace-nowrap">{label}</span></NavLink>)}
        </nav>
        <main className="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8"><div key={pathname} className="page-enter mx-auto w-full max-w-[1500px]"><Outlet /></div></main>
      </div>
    </div>
  )
}
