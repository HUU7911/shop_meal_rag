import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Button, Chip, TextArea } from '@heroui/react'
import { ArrowUp } from 'lucide-react'

const MAX_LENGTH = 10_000

interface Props {
  disabled: boolean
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
            maxLength={MAX_LENGTH}
            placeholder="Hỏi về thực đơn, giá món, đơn hàng hoặc chính sách Shop Meal…"
            aria-label="Tin nhắn"
            className="min-h-0 resize-none border-0 bg-transparent px-3 py-2 text-sm leading-5 shadow-none focus:ring-0"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
          />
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
