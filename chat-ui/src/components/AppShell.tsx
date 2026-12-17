import { useMemo, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useMatch, useNavigate } from 'react-router-dom'
import { Avatar, Button, Chip, Drawer, Input, Separator, Spinner } from '@heroui/react'
import { LogOut, Menu, Moon, Pencil, Plus, Settings, ShieldCheck, Sun, Trash2, User as UserIcon } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { ConversationsProvider, useConversations } from '../context/ConversationsContext'
import { useTheme } from '../context/ThemeContext'
import { useUi } from '../context/UiContext'
import { displayName, errorMessage, groupLabel, titleOf } from '../lib/format'
import type { Conversation } from '../types'

export function AppShell() {
  return (
    <ConversationsProvider>
      <Shell />
    </ConversationsProvider>
  )
}

function Shell() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const [lastPath, setLastPath] = useState(pathname)
  const { theme, toggleTheme } = useTheme()

  if (lastPath !== pathname) {
    setLastPath(pathname)
    setOpen(false)
  }

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-[var(--background)] text-[var(--foreground)]">
      {/* Desktop Sidebar */}
      <aside className="hidden h-full w-[290px] shrink-0 flex-col border-r border-[var(--separator)] bg-[var(--surface)] lg:flex">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      <Drawer.Backdrop isOpen={open} isDismissable onOpenChange={setOpen}>
        <Drawer.Content placement="left" className="w-[300px] max-w-[85vw] p-0">
          <Drawer.Dialog className="flex h-full flex-col bg-[var(--surface)] p-0">
            <SidebarContent />
          </Drawer.Dialog>
        </Drawer.Content>
      </Drawer.Backdrop>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--separator)] bg-[var(--surface)] px-3 lg:hidden">
          <div className="flex items-center gap-2">
            <Button
              isIconOnly
              variant="ghost"
              size="sm"
              aria-label="Mở danh sách trò chuyện"
              onPress={() => setOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>
            <Link to="/chat" className="flex items-center gap-2 font-semibold tracking-tight no-underline">
              <img src="/chatboticon.png" alt="huumodAI Logo" className="h-7 w-7 object-contain" />
              <span>
                huumod<span className="text-[var(--accent)]">AI</span>
              </span>
            </Link>
          </div>
          <Button
            isIconOnly
            variant="ghost"
            size="sm"
            aria-label="Chuyển giao diện sáng/tối"
            onPress={toggleTheme}
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
        </header>

        <main className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

function SidebarContent() {
  const { user, isAdmin, logout } = useAuth()
  const convs = useConversations()
  const { theme, toggleTheme } = useTheme()
  const navigate = useNavigate()

  const groups = useMemo(() => {
    const out: { label: string; items: Conversation[] }[] = []
    for (const c of convs.items) {
      const label = groupLabel(c.modifiedDate)
      const last = out[out.length - 1]
      if (last && last.label === label) {
        last.items.push(c)
      } else {
        out.push({ label, items: [c] })
      }
    }
    return out
  }, [convs.items])

  const name = user ? displayName(user) : ''

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-col gap-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <Link to="/chat" className="flex items-center gap-2.5 text-base font-semibold tracking-tight no-underline">
            <img src="/chatboticon.png" alt="huumodAI Logo" className="h-8 w-8 object-contain" />
            <div className="flex flex-col">
              <span className="leading-tight">
                huumod<span className="text-[var(--accent)]">AI</span>
              </span>
              <span className="text-[11px] font-normal text-[var(--muted)]">Shop Meal Assistant</span>
            </div>
          </Link>
          <Button
            isIconOnly
            variant="ghost"
            size="sm"
            aria-label="Chuyển giao diện sáng/tối"
            onPress={toggleTheme}
            className="hidden lg:inline-flex"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
        </div>

        <Button variant="primary" fullWidth onPress={() => navigate('/chat')}>
          <Plus className="h-4 w-4" />
          Cuộc trò chuyện mới
        </Button>
      </div>

      <Separator />

      <nav className="flex-1 overflow-y-auto px-2.5 py-3" aria-label="Lịch sử trò chuyện">
        {convs.loading && (
          <div className="flex items-center gap-2 px-3 py-4 text-sm text-[var(--muted)]">
            <Spinner size="sm" />
            <span>Đang tải lịch sử…</span>
          </div>
        )}

        {!convs.loading && convs.items.length === 0 && (
          <p className="px-3 py-4 text-xs leading-relaxed text-[var(--muted)]">
            Chưa có cuộc trò chuyện nào. Gửi tin nhắn đầu tiên để bắt đầu.
          </p>
        )}

        <div className="space-y-4">
          {groups.map((g) => (
            <div key={g.label}>
              <h2 className="mb-1.5 px-2.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                {g.label}
              </h2>
              <ul className="space-y-0.5">
                {g.items.map((c) => (
                  <ConversationItem key={c.id} conversation={c} />
                ))}
              </ul>
            </div>
          ))}
        </div>

        {convs.hasMore && (
          <div className="mt-3 px-1">
            <Button
              variant="ghost"
              size="sm"
              fullWidth
              isDisabled={convs.loadingMore}
              onPress={() => void convs.loadMore()}
            >
              {convs.loadingMore ? 'Đang tải…' : 'Tải thêm'}
            </Button>
          </div>
        )}
      </nav>

      <Separator />

      <div className="space-y-3 bg-[var(--surface-secondary)] p-3">
        <div className="flex items-center gap-2.5 px-1">
          <Avatar size="sm" color="accent" variant="soft">
            <Avatar.Fallback>{name.charAt(0).toUpperCase()}</Avatar.Fallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-medium">{name}</div>
            <div className="truncate text-xs text-[var(--muted)]">@{user?.username}</div>
          </div>
          {isAdmin && (
            <Chip size="sm" color="accent" variant="soft">
              <Chip.Label>ADMIN</Chip.Label>
            </Chip>
          )}
        </div>

        <div className="grid grid-cols-2 gap-1 text-xs">
          <NavLink
            to="/profile"
            className={({ isActive }) =>
              `flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium transition-colors no-underline ${
                isActive
                  ? 'bg-[var(--accent)]/12 text-[var(--accent)]'
                  : 'text-[var(--muted)] hover:bg-[var(--surface-tertiary)] hover:text-[var(--foreground)]'
              }`
            }
          >
            <UserIcon className="h-3.5 w-3.5" />
            Hồ sơ
          </NavLink>

          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium transition-colors no-underline ${
                isActive
                  ? 'bg-[var(--accent)]/12 text-[var(--accent)]'
                  : 'text-[var(--muted)] hover:bg-[var(--surface-tertiary)] hover:text-[var(--foreground)]'
              }`
            }
          >
            <Settings className="h-3.5 w-3.5" />
            Cài đặt
          </NavLink>

          {isAdmin && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium transition-colors no-underline ${
                  isActive
                    ? 'bg-[var(--accent)]/12 text-[var(--accent)]'
                    : 'text-[var(--muted)] hover:bg-[var(--surface-tertiary)] hover:text-[var(--foreground)]'
                }`
              }
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Quản trị
            </NavLink>
          )}

          <button
            type="button"
            onClick={() => void logout().then(() => navigate('/login'))}
            className="flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-left font-medium text-[var(--danger)] transition-colors hover:bg-[var(--danger)]/10"
          >
            <LogOut className="h-3.5 w-3.5" />
            Đăng xuất
          </button>
        </div>
      </div>
    </div>
  )
}

function ConversationItem({ conversation }: { conversation: Conversation }) {
  const convs = useConversations()
  const { confirm, toast } = useUi()
  const navigate = useNavigate()

  const activeId = useMatch('/chat/:conversationId')?.params.conversationId
  const active = activeId === conversation.id
  const title = titleOf(conversation)

  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const finished = useRef(false)

  const startEdit = () => {
    finished.current = false
    setDraft(title)
    setEditing(true)
  }

  const finishEdit = async (save: boolean) => {
    if (finished.current) return
    finished.current = true
    setEditing(false)
    const next = draft.trim()
    if (!save || !next || next === title) return
    try {
      await convs.rename(conversation.id, next)
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  const remove = async () => {
    const ok = await confirm({
      title: 'Xóa cuộc trò chuyện?',
      message: `“${title}” và toàn bộ tin nhắn trong đó sẽ bị xóa vĩnh viễn.`,
      confirmLabel: 'Xóa',
      danger: true,
    })
    if (!ok) return
    try {
      await convs.remove(conversation.id)
      if (active) navigate('/chat')
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  return (
    <li
      className={`group flex items-center gap-1 rounded-xl px-2 py-1.5 transition-colors ${
        active
          ? 'bg-[var(--accent)]/12 text-[var(--accent)] font-medium'
          : 'text-[var(--foreground)] hover:bg-[var(--surface-secondary)]'
      }`}
    >
      {editing ? (
        <Input
          autoFocus
          fullWidth
          variant="secondary"
          value={draft}
          maxLength={100}
          aria-label="Tên cuộc trò chuyện"
          className="h-8 text-xs"
          onChange={(e) => setDraft(e.target.value)}
          onBlur={() => void finishEdit(true)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
              e.preventDefault()
              void finishEdit(true)
            } else if (e.key === 'Escape') {
              void finishEdit(false)
            }
          }}
        />
      ) : (
        <>
          <Link
            to={`/chat/${conversation.id}`}
            title={title}
            className="min-w-0 flex-1 truncate px-1 py-0.5 text-sm no-underline text-inherit"
          >
            {title}
          </Link>

          <div className="flex shrink-0 items-center gap-0.5 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
            <Button
              isIconOnly
              size="sm"
              variant="ghost"
              aria-label={`Đổi tên “${title}”`}
              className="h-7 w-7 min-w-7"
              onPress={startEdit}
            >
              <Pencil className="h-3.5 w-3.5" />
            </Button>
            <Button
              isIconOnly
              size="sm"
              variant="ghost"
              aria-label={`Xóa “${title}”`}
              className="h-7 w-7 min-w-7 text-[var(--danger)]"
              onPress={() => void remove()}
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        </>
      )}
    </li>
  )
}
