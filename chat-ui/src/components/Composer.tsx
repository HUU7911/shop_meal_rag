import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { Button, Chip, TextArea } from '@heroui/react'
import { ArrowUp, Mic } from 'lucide-react'
import { useSpeechInput } from '../hooks/useSpeechInput'

const MAX_LENGTH = 1_000 // khớp MESSAGE_MAX_LENGTH của FastAPI
const MIN_HOLD_MS = 400 // ngắn hơn coi như chạm nhầm
const CANCEL_DISTANCE = 60 // kéo lên quá mức này rồi thả thì huỷ

interface Props {
  disabled: boolean
  focusKey?: string
  onSend: (text: string) => void
}

export function Composer({ disabled, focusKey, onSend }: Props) {
  const [text, setText] = useState('')
  const ref = useRef<HTMLTextAreaElement>(null)
  const baseRef = useRef('') // phần đã gõ trước khi bấm micro
  const [hint, setHint] = useState<string | null>(null)
  const pressRef = useRef<{ at: number; y: number } | null>(null)
  const withBase = (spoken: string) =>
      [baseRef.current, spoken].filter(Boolean).join(' ').slice(0, MAX_LENGTH)
  const speech = useSpeechInput(
      (spoken) => setText(withBase(spoken)),
      (spoken) => {
        // Đang chờ câu trả lời thì giữ chữ trong ô, không gửi.
        if (disabled) return setText(withBase(spoken))
        onSend(withBase(spoken))
        setText('')
      },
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

  const startHold = (y: number) => {
    if (disabled || pressRef.current) return
    pressRef.current = { at: Date.now(), y }
    baseRef.current = text.trim()
    setHint(null)
    speech.start()
  }

  const endHold = (y?: number) => {
    const press = pressRef.current
    if (!press) return
    pressRef.current = null
    if (y !== undefined && press.y - y > CANCEL_DISTANCE) return cancel()
    if (Date.now() - press.at < MIN_HOLD_MS) {
      cancel()
      return setHint('Nhấn giữ nút micro để nói, thả ra để gửi.')
    }
    speech.release()
  }

  const onMicDown = (e: PointerEvent<HTMLButtonElement>) => {
    if (e.button !== 0) return
    e.preventDefault()
    e.currentTarget.setPointerCapture(e.pointerId) // ngón tay lệch khỏi nút vẫn nhận sự kiện thả
    startHold(e.clientY)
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
                // Dùng <button> thường để nhận đủ sự kiện nhấn giữ trên cả chuột và cảm ứng.
                <button
                    type="button"
                    disabled={disabled && !speech.listening}
                    aria-label="Nhấn giữ để nói, thả ra để gửi"
                    aria-pressed={speech.listening}
                    title="Nhấn giữ để nói"
                    className={`flex h-10 w-10 shrink-0 touch-none select-none items-center justify-center self-end rounded-xl disabled:opacity-50 ${
                        speech.listening
                            ? 'animate-pulse bg-[var(--danger)] text-white'
                            : 'bg-[var(--default)] text-[var(--accent)]'
                    }`}
                    style={{ WebkitTouchCallout: 'none' }}
                    onPointerDown={onMicDown}
                    onPointerUp={(e) => endHold(e.clientY)}
                    onPointerCancel={() => {
                      pressRef.current = null
                      cancel()
                    }}
                    onContextMenu={(e) => e.preventDefault()}
                    onKeyDown={(e) => {
                      if (e.key !== ' ' && e.key !== 'Enter') return
                      e.preventDefault()
                      if (!e.repeat) startHold(0)
                    }}
                    onKeyUp={(e) => {
                      if (e.key === ' ' || e.key === 'Enter') endHold()
                    }}
                    onBlur={() => endHold()}
                >
                  <Mic className="h-4 w-4" />
                </button>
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

          {(speech.listening || speech.error || hint) && (
              <p
                  role="status"
                  className={`mt-1.5 px-1 text-xs ${speech.error ? 'text-[var(--danger)]' : 'text-[var(--muted)]'}`}
              >
                {speech.error ??
                    (speech.listening
                        ? 'Đang nghe… thả tay để gửi, kéo lên rồi thả để huỷ. Giọng nói do dịch vụ của trình duyệt xử lý.'
                        : hint)}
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