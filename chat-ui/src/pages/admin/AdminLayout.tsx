
import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { Avatar, Button, Chip, Separator } from '@heroui/react'
import {
  Activity,
  Bell,
  BookOpen,
  Database,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  MessageSquareText,
  Moon,
  Sun,
  Users,
  Shield,
  KeyRound,
  BrainCircuit,
  FileText,
  Settings,
  ChartNoAxesCombined,
} from 'lucide-react'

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
  dashboard: 'Tổng quan hệ thống',
  users: 'Quản lý người dùng',
  roles: 'Quản lý vai trò',
  permissions: 'Quản lý phân quyền',
  feedback: 'Phản hồi & đánh giá',
  ingestion: 'Dữ liệu & lập chỉ mục',
  'rag-test': 'Kiểm thử RAG',
  faq: 'Quản lý FAQ',
}

export function AdminLayout() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuth()
  const { theme, toggleTheme } = useTheme()

  const active = pathname.split('/')[2] || 'dashboard'
  const name = user ? displayName(user) : 'Admin User'

  return (
      <div className="flex h-dvh w-full overflow-hidden bg-[#080f22] text-[#dbe5ff]">

        {/* LEFT SIDEBAR */}
        <aside className="hidden h-full w-[248px] shrink-0 border-r border-[#1d2b4b] bg-[#0b142b] lg:flex lg:flex-col">

          {/* BRAND */}
          <div className="flex h-[76px] shrink-0 items-center gap-3 border-b border-[#1d2b4b] px-5">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-500/15 text-indigo-300">
              <BrainCircuit className="h-6 w-6" />
            </div>

            <div>
              <p className="text-sm font-bold tracking-wide text-white">
                SHOP MEAL
              </p>
              <p className="text-[11px] text-[#8393b8]">
                RAG CONTROL CENTER
              </p>
            </div>
          </div>

          {/* MENU TITLE */}
          <div className="px-4 pb-2 pt-6">
            <p className="px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-[#657797]">
              Quản trị hệ thống
            </p>
          </div>

          {/* NAVIGATION */}
          <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto px-3 pb-4">
            {menu.map(({ to, label, icon: Icon }) => (
                <NavLink
                    key={to}
                    to={to}
                    className={({ isActive }) =>
                        `group flex items-center gap-3 rounded-lg px-3 py-3 text-[13px] font-medium transition-all ${
                            isActive
                                ? 'bg-gradient-to-r from-indigo-600 to-blue-600 text-white shadow-lg shadow-indigo-950/40'
                                : 'text-[#a8b6d2] hover:bg-[#172440] hover:text-white'
                        }`
                    }
                >
                  <Icon className="h-[17px] w-[17px] shrink-0" />
                  <span>{label}</span>
                </NavLink>
            ))}
          </nav>

          {/* SYSTEM STATUS */}
          <div className="mx-3 mb-3 rounded-xl border border-[#1d2b4b] bg-[#101d38] p-3">
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-white">
              <Activity className="h-4 w-4 text-emerald-400" />
              Trạng thái hệ thống
              <span className="ml-auto h-2 w-2 rounded-full bg-emerald-400" />
            </div>

            <p className="text-[11px] text-[#8393b8]">
              Khu vực quản trị đang hoạt động
            </p>
          </div>

          {/* ADMIN PROFILE */}
          <Separator className="bg-[#1d2b4b]" />

          <div className="flex items-center gap-2.5 p-4">
            <Avatar size="md" className="bg-indigo-600 text-white">
              <Avatar.Fallback>
                {name.charAt(0).toUpperCase()}
              </Avatar.Fallback>
            </Avatar>

            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-white">
                {name}
              </p>
              <p className="truncate text-[10px] text-[#8393b8]">
                {user?.username ?? 'Administrator'}
              </p>
            </div>

            <Button
                isIconOnly
                size="sm"
                variant="ghost"
                aria-label="Đăng xuất"
                onPress={() => void logout().then(() => navigate('/login'))}
            >
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        </aside>

        {/* MAIN CONTENT */}
        <div className="flex min-w-0 flex-1 flex-col">

          {/* TOP HEADER */}
          <header className="flex h-[68px] shrink-0 items-center justify-between border-b border-[#1d2b4b] bg-[#0b142b] px-4 sm:px-6">

            <div className="min-w-0">
              <p className="truncate text-base font-semibold text-white sm:text-lg">
                {pageNames[active] ?? 'Quản trị hệ thống'}
              </p>

              <p className="hidden text-xs text-[#8191b2] sm:block">
                Giám sát và tối ưu hệ thống Chatbot RAG
              </p>
            </div>

            <div className="flex items-center gap-2">
              <Chip size="sm" color="success" variant="soft" className="hidden sm:flex">
                <Chip.Label>Hệ thống ổn định</Chip.Label>
              </Chip>

              <Button
                  isIconOnly
                  size="sm"
                  variant="ghost"
                  aria-label="Thông báo"
              >
                <Bell className="h-4 w-4" />
              </Button>

              <Button
                  isIconOnly
                  size="sm"
                  variant="ghost"
                  aria-label="Đổi giao diện"
                  onPress={toggleTheme}
              >
                {theme === 'dark'
                    ? <Sun className="h-4 w-4" />
                    : <Moon className="h-4 w-4" />}
              </Button>

              <Button
                  size="sm"
                  variant="secondary"
                  className="hidden sm:inline-flex"
                  onPress={() => navigate('/chat')}
              >
                <MessageSquareText className="h-4 w-4" />
                Mở Chat
              </Button>
            </div>
          </header>

          {/* PAGE CONTENT */}
          <main className="min-h-0 flex-1 overflow-y-auto p-3 sm:p-5 lg:p-6">
            <div className="mx-auto w-full max-w-[1600px]">
              <Outlet />
            </div>
          </main>

          {/* MOBILE MENU */}
          <nav className="grid shrink-0 grid-cols-4 gap-1 border-t border-[#1d2b4b] bg-[#0b142b] p-2 lg:hidden">
            {menu.map(({ to, label, icon: Icon }) => (
                <button
                    key={to}
                    type="button"
                    onClick={() => navigate(to)}
                    className={`flex min-w-0 flex-col items-center gap-1 rounded-lg px-1 py-2 text-[10px] ${
                        active === to.split('/').pop()
                            ? 'bg-indigo-600 text-white'
                            : 'text-[#9aabc9]'
                    }`}
                >
                  <Icon className="h-4 w-4" />
                  <span className="max-w-full truncate">{label}</span>
                </button>
            ))}
          </nav>
        </div>
      </div>
  )
}
