import { BookOpen, ChevronDown, ExternalLink } from 'lucide-react'
import type { ChatMessage, ChatSource } from '../types'

const labels = new Map([
  ['FAQ', 'Hỏi đáp'],
  ['POLICY', 'Chính sách'],
  ['PRODUCT', 'Món ăn'],
  ['DOCUMENT', 'Tài liệu'],
  ['ORDER', 'Đơn hàng'],
])

function safeLink(value: ChatSource['url']) {
  if (typeof value !== 'string' || !/^https?:\/\//i.test(value)) return
  try {
    const url = new URL(value)
    if (!url.username && !url.password) return url.href
  } catch {
    // A bad link should not hide the title or excerpt.
  }
}

export function MessageSources({ sources }: Pick<ChatMessage, 'sources'>) {
  if (!Array.isArray(sources)) return null
  const items = sources.filter((item) => typeof item?.title === 'string' && item.title.trim())
  if (!items.length) return null

  return (
    <details className="group/sources mt-2 border-t border-[var(--separator)] pt-2 text-sm">
      <summary className="flex cursor-pointer list-none items-center gap-2 rounded text-[var(--accent)]">
        <BookOpen className="size-4" aria-hidden />
        Nguồn tham khảo ({items.length})
        <ChevronDown aria-hidden className="size-4 group-open/sources:rotate-180" />
      </summary>
      <ol className="mt-2 space-y-3 [overflow-wrap:anywhere]">
        {items.map((item, index) => {
          const href = safeLink(item.url)
          return (
            <li key={index} className="border-l-2 border-[var(--border)] pl-3">
              <div className="text-xs text-[var(--muted)]">{labels.get(item.type) ?? 'Tài liệu'}</div>
              {href ? (
                <a className="font-medium underline underline-offset-2" href={href}
                  target="_blank" rel="noopener noreferrer">
                  {item.title} <ExternalLink className="inline size-3" aria-hidden />
                </a>
              ) : <span className="font-medium">{item.title}</span>}
              {typeof item.snippet === 'string' && item.snippet.trim() && (
                <p className="mt-1 whitespace-pre-line text-sm leading-relaxed">{item.snippet}</p>
              )}
            </li>
          )
        })}
      </ol>
    </details>
  )
}
