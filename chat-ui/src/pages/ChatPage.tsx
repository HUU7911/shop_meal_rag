import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Alert, Button, Card, Chip, Spinner } from '@heroui/react'
import { ChevronUp, RotateCcw, Sparkles, UtensilsCrossed } from 'lucide-react'
import { chatApi, conversationApi } from '../api'
import { Composer } from '../components/Composer'
import { MessageView } from '../components/MessageView'
import { useAuth } from '../context/AuthContext'
import { useConversations } from '../context/ConversationsContext'
import { useUi } from '../context/UiContext'
import { errorMessage, isTemp, titleOf } from '../lib/format'
import type { ChatMessage } from '../types'

const PAGE_SIZE = 30

const STARTERS = [
  { title: 'Tìm món theo ngân sách', prompt: 'Có món cơm nào dưới 50k không?' },
  { title: 'Gợi ý món ngon hôm nay', prompt: 'Gợi ý cho mình vài món ăn ngon ở Shop Meal' },
  { title: 'Kiểm tra tình trạng món', prompt: 'Cơm gà xối mỡ còn hàng không?' },
  { title: 'Chính sách & giao hàng', prompt: 'Chính sách hủy đơn và giao hàng của Shop Meal thế nào?' },
]

let tempSeq = 0
const tempId = () => `tmp-${Date.now()}-${tempSeq++}`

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
  const [oldestPage, setOldestPage] = useState(0)
  const [loading, setLoading] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const [reloadTick, setReloadTick] = useState(0)

  const scrollRef = useRef<HTMLDivElement>(null)
  const activeRef = useRef(conversationId)
  const skipLoadRef = useRef<string | null>(null)
  const prependHeightRef = useRef<number | null>(null)
  const scrollTargetRef = useRef<ScrollTarget>('bottom')
  activeRef.current = conversationId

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
      void convs.touch(id)
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setSending(false)
    }
  }

  const retry = (index: number) => {
    const failed = messages[index]
    const previous = messages[index - 1]
    if (previous?.role === 'USER') {
      if (failed && isTemp(failed.id)) {
        setMessages((prev) => prev.filter((m) => m.id !== failed.id && m.id !== previous.id))
      }
      void send(previous.content)
    }
  }

  const current = convs.items.find((c) => c.id === conversationId)
  const firstName = user?.firstName || user?.username

  return (
    <section className="flex min-h-0 flex-1 flex-col">
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-[var(--separator)] bg-[var(--surface)] px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <h1 className="truncate text-sm font-semibold sm:text-base">
            {conversationId ? titleOf(current) : 'Cuộc trò chuyện mới'}
          </h1>
          {current?.model && (
            <Chip size="sm" variant="soft" color="accent">
              <Chip.Label>{current.model}</Chip.Label>
            </Chip>
          )}
        </div>
        <Chip size="sm" variant="secondary" color="default" className="hidden sm:inline-flex">
          <Sparkles className="h-3 w-3 text-[var(--accent)]" />
          <Chip.Label>Shop Meal RAG</Chip.Label>
        </Chip>
      </header>

      <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6" ref={scrollRef}>
        <div className="mx-auto flex max-w-3xl flex-col gap-5">
          {loading && (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-[var(--muted)]">
              <Spinner size="sm" />
              <span>Đang tải tin nhắn…</span>
            </div>
          )}

          {loadError && (
            <Alert status="danger">
              <Alert.Indicator />
              <Alert.Content>
                <Alert.Title>{loadError}</Alert.Title>
                <div className="mt-2">
                  <Button size="sm" variant="secondary" onPress={() => setReloadTick((n) => n + 1)}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Tải lại
                  </Button>
                </div>
              </Alert.Content>
            </Alert>
          )}

          {oldestPage > 0 && !loading && (
            <div className="flex justify-center">
              <Button
                size="sm"
                variant="outline"
                isDisabled={loadingOlder}
                onPress={() => void loadOlder()}
              >
                <ChevronUp className="h-4 w-4" />
                {loadingOlder ? 'Đang tải…' : 'Tải tin nhắn cũ hơn'}
              </Button>
            </div>
          )}

          {!loading && !loadError && messages.length === 0 && (
            <div className="flex flex-col items-center py-8 text-center sm:py-14">
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-[var(--accent)]/12 text-[var(--accent)]">
                <UtensilsCrossed className="h-7 w-7" />
              </div>
              <h2 className="text-2xl font-semibold tracking-tight">Xin chào, {firstName}.</h2>
              <p className="mt-1.5 max-w-md text-sm text-[var(--muted)]">
                Hỏi mình về thực đơn, giá món ăn, tình trạng còn hàng hoặc chính sách giao nhận của Shop Meal.
              </p>

              <div className="mt-8 grid w-full grid-cols-1 gap-3 text-left sm:grid-cols-2">
                {STARTERS.map((s) => (
                  <Card
                    key={s.prompt}
                    variant="secondary"
                    className="cursor-pointer border border-[var(--border)] transition-all hover:border-[var(--accent)] hover:shadow-sm"
                  >
                    <button
                      type="button"
                      disabled={sending}
                      onClick={() => void send(s.prompt)}
                      className="w-full cursor-pointer p-3.5 text-left"
                    >
                      <div className="text-xs font-semibold text-[var(--accent)]">{s.title}</div>
                      <div className="mt-1 text-sm text-[var(--foreground)]">{s.prompt}</div>
                    </button>
                  </Card>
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
