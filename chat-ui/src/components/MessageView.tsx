import { useState } from 'react'
import { isTemp } from '../lib/format'
import type { ChatMessage } from '../types'
import { Icon } from './Icons'
import { Markdown } from './Markdown'

const STALE_PENDING_MS = 90_000

interface Props {
  message: ChatMessage
  canRetry: boolean
  onRetry: () => void
}

export function MessageView({ message, canRetry, onRetry }: Props) {
  const [copied, setCopied] = useState(false)

  if (message.role === 'SYSTEM') return null

  if (message.role === 'USER') {
    return (
      <div className="msg msg-user" data-mid={message.id}>
        <div className="bubble">{message.content}</div>
      </div>
    )
  }

  // PENDING còn "sống": đang chờ ở máy này, hoặc mới tạo trên server gần đây.
  const waiting =
    message.status === 'PENDING' && (isTemp(message.id) || Date.now() - Date.parse(message.createdDate) < STALE_PENDING_MS)

  if (waiting) {
    return (
      <div className="msg msg-ai" data-mid={message.id}>
        <div className="typing" role="status" aria-label="Trợ lý đang soạn câu trả lời">
          <span />
          <span />
          <span />
        </div>
      </div>
    )
  }

  if (message.status !== 'COMPLETED') {
    return (
      <div className="msg msg-ai" data-mid={message.id}>
        <div className="msg-error">
          <p>Không tạo được câu trả lời cho tin nhắn này.</p>
          {canRetry && (
            <button className="btn btn-quiet" onClick={onRetry}>
              <Icon name="refresh" size={15} /> Thử lại
            </button>
          )}
        </div>
      </div>
    )
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      // bỏ qua
    }
  }

  return (
    <div className="msg msg-ai" data-mid={message.id}>
      <Markdown text={message.content} />
      <div className="msg-tools">
        <button className="icon-btn" onClick={copy} aria-label={copied ? 'Đã sao chép' : 'Sao chép câu trả lời'}>
          <Icon name={copied ? 'check' : 'copy'} size={16} />
        </button>
      </div>
    </div>
  )
}
