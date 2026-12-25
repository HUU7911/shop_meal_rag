import { useState } from 'react'
import { Alert, Button, Card } from '@heroui/react'
import { Check, Copy, RotateCcw, ThumbsDown, ThumbsUp } from 'lucide-react'
import { feedbackApi } from '../api'
import { isTemp } from '../lib/format'
import type { ChatMessage } from '../types'
import { Markdown } from './Markdown'

const STALE_PENDING_MS = 90_000

type Rating = 'POSITIVE' | 'NEGATIVE'

interface Props {
  message: ChatMessage
  canRetry: boolean
  onRetry: () => void
}

export function MessageView({ message, canRetry, onRetry }: Props) {
  const [copied, setCopied] = useState(false)
  const [rating, setRating] = useState<Rating | null>(null)

  if (message.role === 'SYSTEM') return null

  if (message.role === 'USER') {
    return (
        <div className="message-enter flex justify-end" data-mid={message.id}>
          <div className="max-w-[82%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-[var(--accent)] px-4 py-2.5 text-sm leading-relaxed text-[var(--accent-foreground)] shadow-sm">
            {message.content}
          </div>
        </div>
    )
  }

  const waiting =
      message.status === 'PENDING' &&
      (isTemp(message.id) || Date.now() - Date.parse(message.createdDate) < STALE_PENDING_MS)

  if (waiting) {
    return (
        <div className="message-enter flex items-start" data-mid={message.id}>
          <Card variant="secondary" className="px-4 py-3">
            <div className="flex items-center gap-1.5" role="status" aria-label="Trợ lý đang soạn câu trả lời">
              <span className="typing-dot h-2 w-2 rounded-full bg-[var(--accent)]" />
              <span className="typing-dot h-2 w-2 rounded-full bg-[var(--accent)]" />
              <span className="typing-dot h-2 w-2 rounded-full bg-[var(--accent)]" />
            </div>
          </Card>
        </div>
    )
  }

  if (message.status !== 'COMPLETED') {
    return (
        <div className="message-enter flex items-start" data-mid={message.id}>
          <Alert status="danger" className="max-w-xl">
            <Alert.Indicator />
            <Alert.Content>
              <Alert.Title>Không tạo được câu trả lời cho tin nhắn này.</Alert.Title>
              {canRetry && (
                  <div className="mt-2">
                    <Button size="sm" variant="secondary" onPress={onRetry}>
                      <RotateCcw className="h-3.5 w-3.5" />
                      Thử lại
                    </Button>
                  </div>
              )}
            </Alert.Content>
          </Alert>
        </div>
    )
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      /* ignore */
    }
  }

  const rate = async (value: Rating) => {
    try {
      await feedbackApi.send(message.id, value)
      setRating(value)
    } catch {
      /* gửi lỗi thì nút không đổi màu */
    }
  }

  return (
      <div className="message-enter group flex items-start" data-mid={message.id}>
        <div className="min-w-0 max-w-[82%] space-y-1.5">
          <Card variant="secondary" className="w-fit max-w-full px-4 py-3">
            <Markdown text={message.content} />
          </Card>

          <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
            <Button
                isIconOnly
                size="sm"
                variant="ghost"
                aria-label={copied ? 'Đã sao chép' : 'Sao chép câu trả lời'}
                className="h-7 w-7 min-w-7 text-[var(--muted)]"
                onPress={() => void copy()}
            >
              {copied ? <Check className="h-3.5 w-3.5 text-[var(--success)]" /> : <Copy className="h-3.5 w-3.5" />}
            </Button>

            {(['POSITIVE', 'NEGATIVE'] as const).map((value) => (
                <Button
                    key={value}
                    isIconOnly
                    size="sm"
                    variant="ghost"
                    aria-label={value === 'POSITIVE' ? 'Hữu ích' : 'Chưa đúng'}
                    aria-pressed={rating === value}
                    className={`h-7 w-7 min-w-7 ${rating === value ? 'text-[var(--accent)]' : 'text-[var(--muted)]'}`}
                    onPress={() => void rate(value)}
                >
                  {value === 'POSITIVE' ? (
                      <ThumbsUp className="h-3.5 w-3.5" />
                  ) : (
                      <ThumbsDown className="h-3.5 w-3.5" />
                  )}
                </Button>
            ))}
          </div>
        </div>
      </div>
  )
}