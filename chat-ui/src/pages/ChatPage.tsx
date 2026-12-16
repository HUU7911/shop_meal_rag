import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { chatApi, conversationApi } from '../api'
import { Composer } from '../components/Composer'
import { Icon } from '../components/Icons'
import { MessageView } from '../components/MessageView'
import { useAuth } from '../context/AuthContext'
import { useConversations } from '../context/ConversationsContext'
import { useUi } from '../context/UiContext'
import { errorMessage, titleOf } from '../lib/format'
import type { ChatMessage } from '../types'

const PAGE_SIZE = 30

const STARTERS = [
  'Giải thích sự khác nhau giữa REST và GraphQL',
  'Viết email xin nghỉ phép một ngày thật lịch sự',
  'Gợi ý lịch học tiếng Anh trong 30 ngày',
]

let tempSeq = 0
const tempId = () => `tmp-${Date.now()}-${tempSeq++}`

/**
 * Backend trả tin nhắn theo thứ tự cũ → mới và phân trang từ trang 0.
 * Để mở hội thoại ở tin mới nhất, lấy trang cuối trước (và trang kề trước nếu trang cuối quá ngắn).
 */
async function loadLatest(id: string): Promise<{ items: ChatMessage[]; oldestPage: number }> {
  const first = await conversationApi.messages(id, 0, PAGE_SIZE)
  if (first.totalPage <= 1) return { items: first.data, oldestPage: 0 }

  const lastIndex = first.totalPage - 1
  const last = await conversationApi.messages(id, lastIndex, PAGE_SIZE)
  if (last.data.length >= PAGE_SIZE / 2) return { items: last.data, oldestPage: lastIndex }

  const prev = await conversationApi.messages(id, lastIndex - 1, PAGE_SIZE)
  return { items: [...prev.data, ...last.data], oldestPage: lastIndex - 1 }
}

type ScrollTarget = 'bottom' | { id: string }

export function ChatPage() {
  const { conversationId } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const convs = useConversations()
  const { toast } = useUi()

  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const [oldestPage, setOldestPage] = useState(0)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [reloadTick, setReloadTick] = useState(0)

  const activeRef = useRef(conversationId)
  activeRef.current = conversationId
  // Hội thoại vừa được tạo ngay trước khi điều hướng: không tải lại, giữ tin nhắn tạm đang hiển thị.
  const skipLoadRef = useRef<string | null>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const prependHeightRef = useRef<number | null>(null)
  const scrollTargetRef = useRef<ScrollTarget>('bottom')

  useEffect(() => {
    setLoadError(null)
    if (!conversationId) {
      setMessages([])
      setOldestPage(0)
      setLoading(false)
      return
    }
    if (skipLoadRef.current === conversationId) {
      skipLoadRef.current = null
      return
    }

    let cancelled = false
    setLoading(true)
    setMessages([])
    loadLatest(conversationId)
      .then(({ items, oldestPage: page }) => {
        if (cancelled) return
        setMessages(items)
        setOldestPage(page)
      })
      .catch((e) => {
        if (!cancelled) setLoadError(errorMessage(e))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [conversationId, reloadTick])

  // Cuộn: giữ nguyên vị trí khi chèn tin cũ; mở đầu câu trả lời mới; còn lại cuộn xuống cuối.
  useLayoutEffect(() => {
    const el = scrollRef.current
    if (!el) return
    if (prependHeightRef.current !== null) {
      el.scrollTop += el.scrollHeight - prependHeightRef.current
      prependHeightRef.current = null
      return
    }
    const target = scrollTargetRef.current
    scrollTargetRef.current = 'bottom'
    if (target !== 'bottom') {
      const node = el.querySelector(`[data-mid="${target.id}"]`)
      if (node) {
        node.scrollIntoView({ block: 'start' })
        return
      }
    }
    el.scrollTop = el.scrollHeight
  }, [messages])

  const loadOlder = async () => {
    if (!conversationId || oldestPage === 0 || loadingOlder) return
    setLoadingOlder(true)
    try {
      const res = await conversationApi.messages(conversationId, oldestPage - 1, PAGE_SIZE)
      prependHeightRef.current = scrollRef.current?.scrollHeight ?? null
      setMessages((prev) => {
        const seen = new Set(prev.map((m) => m.id))
        return [...res.data.filter((m) => !seen.has(m.id)), ...prev]
      })
      setOldestPage(oldestPage - 1)
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setLoadingOlder(false)
    }
  }

  const send = async (text: string) => {
    if (sending) return
    setSending(true)
    try {
      let id = conversationId
      if (!id) {
        const created = await convs.create()
        id = created.id
        skipLoadRef.current = id
        navigate(`/chat/${id}`)
      }

      const now = new Date().toISOString()
      const userTemp: ChatMessage = {
        id: tempId(),
        conversationId: id,
        role: 'USER',
        content: text,
        status: 'COMPLETED',
        createdDate: now,
      }
      const aiTemp: ChatMessage = { ...userTemp, id: tempId(), role: 'ASSISTANT', content: '', status: 'PENDING' }
      setMessages((prev) => [...prev, userTemp, aiTemp])

      try {
        const turn = await chatApi.send(id, text)
        if (activeRef.current === id) {
          scrollTargetRef.current = { id: turn.assistantMessage.id }
          setMessages((prev) => [
            ...prev.filter((m) => m.id !== userTemp.id && m.id !== aiTemp.id),
            turn.userMessage,
            turn.assistantMessage,
          ])
        }
      } catch (e) {
        if (activeRef.current === id) {
          // ChatService lưu USER + ASSISTANT(FAILED) trước khi trả 503 nếu RAG lỗi.
          // Tải lại từ server để thay các message tạm bằng đúng dữ liệu đã persist.
          try {
            const latest = await loadLatest(id)
            if (activeRef.current === id) {
              setMessages(latest.items)
              setOldestPage(latest.oldestPage)
            }
          } catch {
            setMessages((prev) => prev.map((m) => (m.id === aiTemp.id ? { ...m, status: 'FAILED' } : m)))
          }
        }
        toast(errorMessage(e), 'error')
      }
      void convs.touch(id) // cập nhật tiêu đề tự đặt và đưa lên đầu danh sách
    } catch (e) {
      toast(errorMessage(e), 'error') // lỗi khi tạo hội thoại
    } finally {
      setSending(false)
    }
  }

  const retry = (index: number) => {
    const previous = messages[index - 1]
    if (previous?.role === 'USER') void send(previous.content)
  }

  const current = convs.items.find((c) => c.id === conversationId)
  const firstName = user?.firstName || user?.username

  return (
    <section className="chat">
      <header className="chat-head">
        <h1 className="chat-title">{conversationId ? titleOf(current) : 'Cuộc trò chuyện mới'}</h1>
        {current && <span className="model-tag">{current.model}</span>}
      </header>

      <div className="transcript" ref={scrollRef}>
        <div className="transcript-inner">
          {loading && <p className="muted center">Đang tải tin nhắn…</p>}

          {loadError && (
            <div className="notice notice-error">
              <span>{loadError}</span>
              <button className="btn" onClick={() => setReloadTick((n) => n + 1)}>
                <Icon name="refresh" size={15} /> Tải lại
              </button>
            </div>
          )}

          {oldestPage > 0 && !loading && (
            <button className="btn btn-quiet load-older" onClick={() => void loadOlder()} disabled={loadingOlder}>
              <Icon name="chevronUp" size={16} /> {loadingOlder ? 'Đang tải…' : 'Tải tin nhắn cũ hơn'}
            </button>
          )}

          {!loading && !loadError && messages.length === 0 && (
            <div className="empty">
              <h2>Xin chào, {firstName}.</h2>
              <p>Bạn muốn hỏi hay nhờ trợ lý làm gì hôm nay?</p>
              <div className="starters">
                {STARTERS.map((s) => (
                  <button key={s} className="btn" disabled={sending} onClick={() => void send(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, i) => (
            <MessageView
              key={m.id}
              message={m}
              canRetry={i === messages.length - 1 && !sending}
              onRetry={() => retry(i)}
            />
          ))}
        </div>
      </div>

      <Composer disabled={sending} focusKey={conversationId ?? 'new'} onSend={(text) => void send(text)} />
    </section>
  )
}
