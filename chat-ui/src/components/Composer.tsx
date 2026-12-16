import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Icon } from './Icons'

const MAX_LENGTH = 10_000 // khớp @Size(max = 10000) ở ChatMessageRequest

interface Props {
  disabled: boolean
  /** Đổi giá trị này (ví dụ id cuộc trò chuyện) để đưa con trỏ về ô nhập. */
  focusKey?: string
  onSend: (text: string) => void
}

export function Composer({ disabled, focusKey, onSend }: Props) {
  const [text, setText] = useState('')
  const ref = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 220)}px`
  }, [text])

  useEffect(() => {
    ref.current?.focus()
  }, [focusKey])

  const submit = () => {
    const value = text.trim()
    if (!value || disabled) return
    onSend(value)
    setText('')
  }

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    // isComposing: tránh gửi nhầm khi đang gõ dấu tiếng Việt bằng Telex/VNI.
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit()
    }
  }

  return (
    <div className="composer-wrap">
      <div className="composer">
        <textarea
          ref={ref}
          rows={1}
          value={text}
          maxLength={MAX_LENGTH}
          placeholder="Nhập tin nhắn…"
          aria-label="Tin nhắn"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
        />
        <button className="send" onClick={submit} disabled={disabled || !text.trim()} aria-label="Gửi tin nhắn">
          <Icon name="up" size={18} />
        </button>
      </div>
      <p className="hint">
        Nhấn Enter để gửi, Shift + Enter để xuống dòng.
        {text.length > MAX_LENGTH * 0.9 && ` Đã dùng ${text.length}/${MAX_LENGTH} ký tự.`}
      </p>
    </div>
  )
}
