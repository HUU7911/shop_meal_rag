import { useState } from 'react'
import { Button, Card } from '@heroui/react'
import { ragApi, type RagTestResult } from '../../api'
import { useUi } from '../../context/UiContext'
import { errorMessage } from '../../lib/format'

export function RagTestPage() {
    const { toast } = useUi()
    const [question, setQuestion] = useState('')
    const [result, setResult] = useState<RagTestResult | null>(null)
    const [loading, setLoading] = useState(false)

    const run = async () => {
        setLoading(true)
        setResult(null)
        try {
            setResult(await ragApi.test(question.trim()))
        } catch (e) {
            toast(errorMessage(e), 'error')
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="space-y-3">
      <textarea
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 text-sm"
          rows={3}
          maxLength={1000}
          placeholder="Nhập câu hỏi để thử..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
      />
            <Button size="sm" isDisabled={loading || !question.trim()} onPress={() => void run()}>
                {loading ? 'Đang chạy…' : 'Chạy thử'}
            </Button>

            {result && (
                <Card className="space-y-2 border border-[var(--border)] p-4 text-sm">
                    <p className="whitespace-pre-wrap">{result.answer}</p>
                    <p className="text-[var(--muted)]">
                        {result.intent} · {result.metadata?.model ?? 'không dùng LLM'} ·{' '}
                        {result.metadata?.retrievalCount ?? 0} đoạn
                        {result.metadata?.fallback && ` · ${result.metadata.fallback}`}
                    </p>
                    <details>
                        <summary className="cursor-pointer">Nguồn và trace</summary>
                        <pre className="max-h-96 overflow-auto whitespace-pre-wrap text-xs">
              {JSON.stringify({ sources: result.sources, trace: result.trace }, null, 2)}
            </pre>
                    </details>
                </Card>
            )}
        </div>
    )
}