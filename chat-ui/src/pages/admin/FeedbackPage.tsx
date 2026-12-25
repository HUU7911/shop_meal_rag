import { Button, Card } from '@heroui/react'
import { adminApi } from '../../api'
import { useUi } from '../../context/UiContext'
import { useLoad } from '../../hooks/useLoad'
import { errorMessage } from '../../lib/format'

export function FeedbackPage() {
    const { toast } = useUi()
    const { data, error, loading, reload } = useLoad(() => adminApi.feedback())

    const resolve = async (id: string) => {
        try {
            await adminApi.resolve(id)
            await reload()
        } catch (e) {
            toast(errorMessage(e), 'error')
        }
    }

    if (loading && !data) return <p>Đang tải…</p>
    if (error) return <p className="text-[var(--danger)]">{error}</p>
    if (!data?.data.length) return <p>Không có phản hồi nào cần xử lý.</p>

    return (
        <div className="space-y-3">
            <p className="text-sm text-[var(--muted)]">{data.totalElements} câu chưa xử lý</p>
            {data.data.map((f) => (
                <Card key={f.id} className="space-y-2 border border-[var(--border)] p-4 text-sm">
                    <p className="font-semibold">{f.question}</p>
                    <p className="whitespace-pre-wrap">{f.answer}</p>
                    <p className="text-[var(--muted)]">
                        {f.intent ?? '—'} · {f.model ?? 'không dùng LLM'} · {f.latencyMs ?? '—'} ms
                        {f.fallbackReason && ` · ${f.fallbackReason}`}
                    </p>
                    <details>
                        <summary className="cursor-pointer">Nguồn và trace</summary>
                        <pre className="max-h-64 overflow-auto whitespace-pre-wrap text-xs">
              {f.sources}
                            {'\n\n'}
                            {f.trace}
            </pre>
                    </details>
                    <Button size="sm" variant="secondary" onPress={() => void resolve(f.id)}>
                        Đánh dấu đã xử lý
                    </Button>
                </Card>
            ))}
        </div>
    )
}