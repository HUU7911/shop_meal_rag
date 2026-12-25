import { useEffect } from 'react'
import { Button, Card } from '@heroui/react'
import { ingestionApi, type IngestionRun } from '../../api'
import { useUi } from '../../context/UiContext'
import { useLoad } from '../../hooks/useLoad'
import { errorMessage } from '../../lib/format'

export function IngestionPage() {
    const { confirm, toast } = useUi()
    const { data, error, reload } = useLoad(() => ingestionApi.list())
    const running = data?.some((r) => r.status === 'RUNNING') ?? false

    // đang chạy thì tự tải lại mỗi 3 giây
    useEffect(() => {
        if (!running) return
        const timer = window.setInterval(() => void reload(), 3000)
        return () => window.clearInterval(timer)
    }, [running, reload])

    const start = async (mode: IngestionRun['mode']) => {
        if (mode === 'full') {
            const ok = await confirm({
                title: 'Lập lại toàn bộ chỉ mục?',
                message: 'Việc này tốn thời gian và RAM.',
                confirmLabel: 'Chạy',
                danger: true,
            })
            if (!ok) return
        }
        try {
            await ingestionApi.run(mode)
            await reload()
        } catch (e) {
            toast(errorMessage(e), 'error')
        }
    }

    return (
        <div className="space-y-3">
            <div className="flex gap-2">
                <Button size="sm" isDisabled={running} onPress={() => void start('incremental')}>
                    Cập nhật phần thay đổi
                </Button>
                <Button size="sm" variant="secondary" isDisabled={running} onPress={() => void start('full')}>
                    Lập lại toàn bộ
                </Button>
            </div>
            {error && <p className="text-[var(--danger)]">{error}</p>}
            {data?.length === 0 && <p>Chưa có lượt chạy nào.</p>}
            {data?.map((r) => (
                <Card key={r.runId} className="border border-[var(--border)] p-4 text-sm">
                    <p className="font-semibold">
                        #{r.runId} · {r.mode} · {r.status}
                    </p>
                    <p className="text-[var(--muted)]">
                        {r.startedAt} · thêm {r.added} · sửa {r.updated} · xóa {r.deleted} · bỏ qua {r.skipped}
                    </p>
                    {r.error && <p className="whitespace-pre-wrap text-[var(--danger)]">{r.error}</p>}
                </Card>
            ))}
        </div>
    )
}