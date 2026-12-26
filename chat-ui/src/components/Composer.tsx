import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Button, Chip, TextArea } from '@heroui/react'
import { ArrowUp, Mic, Square } from 'lucide-react'
import { useSpeechInput } from '../hooks/useSpeechInput'

const MAX_LENGTH = 10_000

interface Props {
  disabled: boolean
  focusKey?: string
  onSend: (text: string) => void
}

export function Composer({ disabled, focusKey, onSend }: Props) {
  const [text, setText] = useState('')
  const ref = useRef<HTMLTextAreaElement>(null)
  const baseRef = useRef('') // phần đã gõ trước khi bấm micro
  const speech = useSpeechInput((spoken) =>
      setText([baseRef.current, spoken].filter(Boolean).join(' ').slice(0, MAX_LENGTH)),
  )
  const { cancel } = speech

  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 220)}px`
  }, [text])

  useEffect(() => {
    ref.current?.focus()
    return cancel // đổi cuộc trò chuyện thì tắt micro
  }, [focusKey, cancel])

  const toggleMic = () => {
    if (speech.listening) return speech.stop()
    baseRef.current = text.trim()
    speech.start()
  }

  const submit = () => {
    const value = text.trim()
    if (!value || disabled) return
    cancel()
    onSend(value)
    setText('')
  }

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit()
    }
  }

  return (
      <div className="shrink-0 border-t border-[var(--separator)] bg-[var(--background)] px-4 py-3 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <div className="flex items-center gap-2 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-2 shadow-sm transition-colors focus-within:border-[var(--accent)]">
            <TextArea
                ref={ref}
                rows={1}
                fullWidth
                variant="secondary"
                value={text}
                readOnly={speech.listening}
                maxLength={MAX_LENGTH}
                placeholder="Hỏi về thực đơn, giá món, đơn hàng hoặc chính sách Shop Meal…"
                aria-label="Tin nhắn"
                className="min-h-0 resize-none border-0 bg-transparent px-3 py-2 text-sm leading-5 shadow-none focus:ring-0"
                onChange={(e) => setText(e.target.value)}
                onKeyDown={onKeyDown}
            />
            {speech.supported && (
                <Button
                    isIconOnly
                    variant={speech.listening ? 'danger' : 'secondary'}
                    size="md"
                    isDisabled={disabled && !speech.listening}
                    aria-label={speech.listening ? 'Dừng ghi âm' : 'Nói để chọn món'}
                    aria-pressed={speech.listening}
                    className="shrink-0 self-end rounded-xl"
                    onPress={toggleMic}
                >
                  {speech.listening ? <Square className="h-4 w-4 animate-pulse" /> : <Mic className="h-4 w-4" />}
                </Button>
            )}
            <Button
                isIconOnly
                variant="primary"
                size="md"
                isDisabled={disabled || !text.trim()}
                aria-label="Gửi tin nhắn"
                className="shrink-0 self-end rounded-xl"
                onPress={submit}
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          </div>

          {(speech.listening || speech.error) && (
              <p
                  role="status"
                  className={`mt-1.5 px-1 text-xs ${speech.error ? 'text-[var(--danger)]' : 'text-[var(--muted)]'}`}
              >
                {speech.error ??
                    'Đang nghe… ví dụ “Có món cơm nào dưới năm mươi nghìn?”. Giọng nói do dịch vụ của trình duyệt xử lý.'}
              </p>
          )}

          {text.length > MAX_LENGTH * 0.9 && (
              <div className="mt-1.5 flex justify-end px-1">
                <Chip size="sm" color="warning" variant="soft">
                  <Chip.Label>
                    {text.length}/{MAX_LENGTH}
                  </Chip.Label>
                </Chip>
              </div>
          )}
        </div>
      </div>
  )
}