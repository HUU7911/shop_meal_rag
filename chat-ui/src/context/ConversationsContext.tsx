import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { conversationApi } from '../api'
import { errorMessage } from '../lib/format'
import type { Conversation } from '../types'
import { useUi } from './UiContext'

const PAGE_SIZE = 20

interface ConversationsValue {
  items: Conversation[]
  loading: boolean
  loadingMore: boolean
  hasMore: boolean
  loadMore: () => Promise<void>
  create: (title?: string) => Promise<Conversation>
  rename: (id: string, title: string) => Promise<void>
  remove: (id: string) => Promise<void>
  /** Tải lại một cuộc trò chuyện (tiêu đề tự đặt, modifiedDate) và đưa lên đầu danh sách. */
  touch: (id: string) => Promise<void>
}

const Ctx = createContext<ConversationsValue | null>(null)

export function useConversations(): ConversationsValue {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useConversations phải nằm trong <ConversationsProvider>')
  return ctx
}

export function ConversationsProvider({ children }: { children: ReactNode }) {
  const { toast } = useUi()
  const [items, setItems] = useState<Conversation[]>([])
  const [nextPage, setNextPage] = useState(0)
  const [totalPage, setTotalPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)

  const fetchPage = useCallback(async (page: number) => {
    const res = await conversationApi.list(page, PAGE_SIZE)
    // Danh sách sắp theo modifiedDate nên các trang có thể lệch nhau; gộp theo id để tránh trùng.
    setItems((prev) => {
      if (page === 0) return res.data
      const seen = new Set(prev.map((c) => c.id))
      return [...prev, ...res.data.filter((c) => !seen.has(c.id))]
    })
    setNextPage(res.currentPage + 1)
    setTotalPage(res.totalPage)
  }, [])

  useEffect(() => {
    fetchPage(0)
      .catch((e) => toast(errorMessage(e), 'error'))
      .finally(() => setLoading(false))
  }, [fetchPage, toast])

  const loadMore = useCallback(async () => {
    setLoadingMore(true)
    try {
      await fetchPage(nextPage)
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setLoadingMore(false)
    }
  }, [fetchPage, nextPage, toast])

  const create = useCallback(async (title?: string) => {
    const created = await conversationApi.create(title)
    setItems((prev) => [created, ...prev])
    return created
  }, [])

  const rename = useCallback(async (id: string, title: string) => {
    const updated = await conversationApi.rename(id, title)
    setItems((prev) => prev.map((c) => (c.id === id ? updated : c)))
  }, [])

  const remove = useCallback(async (id: string) => {
    await conversationApi.remove(id)
    setItems((prev) => prev.filter((c) => c.id !== id))
  }, [])

  const touch = useCallback(async (id: string) => {
    try {
      const fresh = await conversationApi.get(id)
      setItems((prev) => [fresh, ...prev.filter((c) => c.id !== id)])
    } catch {
      // Không quan trọng: danh sách sẽ đồng bộ ở lần tải sau.
    }
  }, [])

  const value = useMemo<ConversationsValue>(
    () => ({
      items,
      loading,
      loadingMore,
      hasMore: nextPage < totalPage,
      loadMore,
      create,
      rename,
      remove,
      touch,
    }),
    [items, loading, loadingMore, nextPage, totalPage, loadMore, create, rename, remove, touch],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
