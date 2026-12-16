
import { useMemo, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useMatch, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ConversationsProvider, useConversations } from '../context/ConversationsContext'
import { useUi } from '../context/UiContext'
import { displayName, errorMessage, groupLabel, titleOf } from '../lib/format'
import type { Conversation } from '../types'
import { Icon } from './Icons'

const brandLogoStyle = {
  width: 36,
  height: 36,
  objectFit: 'contain' as const,
  flexShrink: 0,
}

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

  if (lastPath !== pathname) {
    setLastPath(pathname)
    setOpen(false)
  }

  return (
      <div className="shell" data-sidebar={open ? 'open' : 'closed'}>
        <Sidebar />

        <div className="scrim" onClick={() => setOpen(false)} />

        <div className="main">
          <header className="topbar-mobile">
            <button
                className="icon-btn"
                aria-label="Mở danh sách trò chuyện"
                onClick={() => setOpen(true)}
            >
              <Icon name="menu" />
            </button>

            <Link to="/chat" className="brand">
              <img
                  src="/chatboticon.png"
                  alt="huumodAI Logo"
                  style={{ ...brandLogoStyle, width: 27, height: 27 }}
              />
              <span>
              huumod<span style={{ color: '#a879f5' }}>AI</span>
            </span>
            </Link>
          </header>

          <Outlet />
        </div>
      </div>
  )
}

function Sidebar() {
  const { user, isAdmin, logout } = useAuth()
  const convs = useConversations()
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
      <aside className="sidebar">
        <div className="sidebar-top">
          <Link to="/chat" className="brand">
            <img
                src="/chatboticon.png"
                alt="huumodAI Logo"
                style={brandLogoStyle}
            />
            <span>
            huumod<span style={{ color: '#a879f5' }}>AI</span>
          </span>
          </Link>

          <button
              className="btn btn-primary btn-block"
              onClick={() => navigate('/chat')}
          >
            <Icon name="plus" size={16} />
            Cuộc trò chuyện mới
          </button>
        </div>

        <nav className="conv-list" aria-label="Lịch sử trò chuyện">
          {convs.loading && (
              <p className="muted pad">Đang tải…</p>
          )}

          {!convs.loading && convs.items.length === 0 && (
              <p className="muted pad">
                Chưa có cuộc trò chuyện nào. Gửi tin nhắn đầu tiên để bắt đầu.
              </p>
          )}

          {groups.map((g) => (
              <div key={g.label}>
                <h2 className="group-label">{g.label}</h2>

                <ul>
                  {g.items.map((c) => (
                      <ConversationItem
                          key={c.id}
                          conversation={c}
                      />
                  ))}
                </ul>
              </div>
          ))}

          {convs.hasMore && (
              <button
                  className="btn btn-quiet btn-block"
                  onClick={() => void convs.loadMore()}
                  disabled={convs.loadingMore}
              >
                {convs.loadingMore ? 'Đang tải…' : 'Tải thêm'}
              </button>
          )}
        </nav>

        <div className="sidebar-foot">
          <div className="who">
          <span className="avatar" aria-hidden="true">
            {name.charAt(0).toUpperCase()}
          </span>

            <div className="who-text">
              <div className="who-name">{name}</div>
              <div className="who-sub">@{user?.username}</div>
            </div>
          </div>

          <div className="foot-links">
            <NavLink to="/profile">Hồ sơ</NavLink>
            <NavLink to="/settings">Cài đặt</NavLink>

            {isAdmin && (
                <NavLink to="/admin">Quản trị</NavLink>
            )}

            <button
                onClick={() => void logout().then(() => navigate('/login'))}
            >
              Đăng xuất
            </button>
          </div>
        </div>
      </aside>
  )
}

function ConversationItem({
                            conversation,
                          }: {
  conversation: Conversation
}) {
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

      if (active) {
        navigate('/chat')
      }
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  return (
      <li className={`conv${active ? ' is-active' : ''}`}>
        {editing ? (
            <input
                className="conv-edit"
                autoFocus
                value={draft}
                maxLength={100}
                aria-label="Tên cuộc trò chuyện"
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
                  className="conv-link"
                  to={`/chat/${conversation.id}`}
                  title={title}
              >
                {title}
              </Link>

              <span className="conv-actions">
            <button
                className="icon-btn"
                aria-label={`Đổi tên “${title}”`}
                onClick={startEdit}
            >
              <Icon name="pencil" size={15} />
            </button>

            <button
                className="icon-btn"
                aria-label={`Xóa “${title}”`}
                onClick={() => void remove()}
            >
              <Icon name="trash" size={15} />
            </button>
          </span>
            </>
        )}
      </li>
  )
}
