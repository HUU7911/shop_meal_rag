import { memo, useRef, useState, type ReactNode } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Button } from '@heroui/react'
import { Check, Copy } from 'lucide-react'

function CodeBlock({ children }: { children?: ReactNode }) {
  const ref = useRef<HTMLPreElement>(null)
  const [copied, setCopied] = useState(false)

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(ref.current?.innerText ?? '')
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      /* Clipboard may be blocked in non-HTTPS contexts */
    }
  }

  return (
    <div className="relative my-3 overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)]">
      <Button
        isIconOnly
        size="sm"
        variant="ghost"
        aria-label={copied ? 'Đã sao chép' : 'Sao chép mã'}
        className="absolute right-2 top-2 h-7 w-7 min-w-7"
        onPress={() => void copy()}
      >
        {copied ? <Check className="h-3.5 w-3.5 text-[var(--success)]" /> : <Copy className="h-3.5 w-3.5" />}
      </Button>
      <pre ref={ref}>{children}</pre>
    </div>
  )
}

const components: Components = {
  a: ({ href, title, children }) => (
    <a href={href} title={title} target="_blank" rel="noopener noreferrer">{children}</a>
  ),
  pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
  table: ({ children }) => (
    <div className="table-wrap">
      <table>{children}</table>
    </div>
  ),
}

export const Markdown = memo(function Markdown({ text }: { text: string }) {
  return (
    <div className="prose">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  )
})
