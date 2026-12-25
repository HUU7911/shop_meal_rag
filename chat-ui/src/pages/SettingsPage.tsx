import { useNavigate } from 'react-router-dom'
import { Alert, Avatar, Button, Card, Chip } from '@heroui/react'
import { ArrowUpRight, LogOut, Moon, Settings as SettingsIcon, ShieldCheck, Sun, User as UserIcon } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { displayName } from '../lib/format'

export function SettingsPage() {
  const { user, isAdmin, logout } = useAuth()
  const { theme, setTheme } = useTheme()
  const navigate = useNavigate()

  const signOut = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-8 sm:px-6">
      <div className="page-enter mx-auto max-w-2xl space-y-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-[var(--accent)]">SHOP MEAL / PREFERENCES</p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight">Cài đặt</h1>
            <p className="mt-1 text-sm text-[var(--muted)]">Tùy chỉnh giao diện hiển thị và quản lý phiên đăng nhập.</p>
          </div>
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent)]/12 text-[var(--accent)]">
            <SettingsIcon className="h-5 w-5" />
          </div>
        </div>

        {/* Theme Section */}
        <Card className="border border-[var(--border)]">
          <Card.Header className="border-b border-[var(--separator)] px-6 py-4">
            <Card.Title className="text-base">Giao diện hiển thị</Card.Title>
            <Card.Description>Chọn chế độ sáng hoặc tối phù hợp với môi trường làm việc.</Card.Description>
          </Card.Header>
          <Card.Content className="grid grid-cols-1 gap-3 p-6 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => setTheme('light')}
              aria-pressed={theme === 'light'}
              className={`flex cursor-pointer items-center gap-3 rounded-xl border p-4 text-left transition-all ${
                theme === 'light'
                  ? 'border-[var(--accent)] bg-[var(--accent)]/8 ring-1 ring-[var(--accent)]'
                  : 'border-[var(--border)] bg-[var(--surface-secondary)] hover:border-[var(--muted)]'
              }`}
            >
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-amber-500 shadow-sm">
                <Sun className="h-5 w-5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold">Giao diện sáng</div>
                <div className="text-xs text-[var(--muted)]">Nền sáng, rõ nét ban ngày</div>
              </div>
              {theme === 'light' && (
                <Chip size="sm" color="accent" variant="soft">
                  <Chip.Label>Đang dùng</Chip.Label>
                </Chip>
              )}
            </button>

            <button
              type="button"
              onClick={() => setTheme('dark')}
              aria-pressed={theme === 'dark'}
              className={`flex cursor-pointer items-center gap-3 rounded-xl border p-4 text-left transition-all ${
                theme === 'dark'
                  ? 'border-[var(--accent)] bg-[var(--accent)]/8 ring-1 ring-[var(--accent)]'
                  : 'border-[var(--border)] bg-[var(--surface-secondary)] hover:border-[var(--muted)]'
              }`}
            >
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-zinc-900 text-violet-400 shadow-sm">
                <Moon className="h-5 w-5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-semibold">Giao diện tối</div>
                <div className="text-xs text-[var(--muted)]">Dịu mắt khi dùng ban đêm</div>
              </div>
              {theme === 'dark' && (
                <Chip size="sm" color="accent" variant="soft">
                  <Chip.Label>Đang dùng</Chip.Label>
                </Chip>
              )}
            </button>
          </Card.Content>
        </Card>

        {/* Account Section */}
        <Card className="border border-[var(--border)]">
          <Card.Header className="border-b border-[var(--separator)] px-6 py-4">
            <Card.Title className="text-base">Tài khoản</Card.Title>
            <Card.Description>Thông tin phiên đăng nhập hiện tại của bạn.</Card.Description>
          </Card.Header>
          <Card.Content className="space-y-4 p-6">
            <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--separator)] bg-[var(--surface-secondary)] p-3.5">
              <Avatar size="md" color="accent" variant="soft">
                <Avatar.Fallback>{displayName(user!).charAt(0).toUpperCase()}</Avatar.Fallback>
              </Avatar>
              <div className="min-w-0 flex-1">
                <div className="truncate font-semibold">{displayName(user!)}</div>
                <div className="truncate text-xs text-[var(--muted)]">@{user?.username}</div>
              </div>
              <Chip size="sm" color="success" variant="soft">
                <Chip.Label>Đang đăng nhập</Chip.Label>
              </Chip>
            </div>

            <div className="flex flex-wrap gap-2.5">
              <Button variant="secondary" onPress={() => navigate('/profile')}>
                <UserIcon className="h-4 w-4" />
                Chỉnh sửa hồ sơ
                <ArrowUpRight className="h-4 w-4" />
              </Button>
              {isAdmin && (
                <Button variant="secondary" onPress={() => navigate('/admin')}>
                  <ShieldCheck className="h-4 w-4" />
                  Khu vực quản trị
                  <ArrowUpRight className="h-4 w-4" />
                </Button>
              )}
              <Button variant="danger-soft" onPress={() => void signOut()}>
                <LogOut className="h-4 w-4" />
                Đăng xuất
              </Button>
            </div>
          </Card.Content>
        </Card>

        {isAdmin && (
          <Alert status="accent">
            <Alert.Indicator />
            <Alert.Content>
              <Alert.Title>Bạn đang sử dụng tài khoản quản trị</Alert.Title>
              <Alert.Description>
                Quản lý người dùng, vai trò và quyền truy cập tại khu vực quản trị.
              </Alert.Description>
            </Alert.Content>
            <Button size="sm" variant="primary" onPress={() => navigate('/admin')} className="shrink-0 self-center">
              Mở quản trị
            </Button>
          </Alert>
        )}
      </div>
    </div>
  )
}
