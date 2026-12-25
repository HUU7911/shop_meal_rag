import { useEffect, useState, type ReactNode } from 'react'
import { request } from '../../lib/http'

interface Dashboard {
    total: number; previousTotal: number; success: number; fallback: number
    avgLatencyMs: number; p95LatencyMs: number; tokensIn: number; tokensOut: number
    volume: number[]; intents: Record<string, number>
    stages: { name: string; count: number; avgMs: number; p95Ms: number }[]
    avgTopScore: number; scoredCount: number
    positive: number; negative: number; unresolved: number
    health: Record<string, unknown>
    runs: { runId: number; mode: string; status: string; added: number; updated: number; deleted: number }[]
}

const STAGES: Record<string, string> = {
    rewrite: 'Viết lại câu hỏi', route: 'Phân loại', retrieve: 'Truy xuất',
    rerank: 'Xếp hạng lại', tools: 'Công cụ', generate: 'Sinh câu trả lời',
}
const RANGES = [[24, '24 giờ'], [168, '7 ngày'], [720, '30 ngày']] as const

const percent = (a: number, b: number) => (b ? `${((a / b) * 100).toFixed(1)}%` : '—')
const time = (ms: number) => (ms >= 1000 ? `${(ms / 1000).toFixed(2)}s` : `${ms}ms`)
const number = (n: number) => n.toLocaleString('vi-VN')

function Panel({ title, children, className = '' }: { title: string; children: ReactNode; className?: string }) {
    return (
        <section className={`rounded-xl border border-[#1f2d5c] bg-[#0f1838] p-4 ${className}`}>
            <h2 className="mb-3 text-sm font-semibold text-white">{title}</h2>
            {children}
        </section>
    )
}

function Stat({ label, value, note, color }: { label: string; value: string; note: string; color: string }) {
    return (
        <div className="rounded-xl border border-[#1f2d5c] bg-[#0f1838] p-4" style={{ borderTop: `2px solid ${color}` }}>
            <p className="text-xs text-[#9aa8d4]">{label}</p>
            <p className="mt-1 text-2xl font-semibold text-white">{value}</p>
            <p className="mt-1 text-xs" style={{ color }}>{note}</p>
        </div>
    )
}

function Bar({ label, value, max, text }: { label: string; value: number; max: number; text: string }) {
    return (
        <div className="grid grid-cols-[9rem_1fr_auto] items-center gap-3 py-1 text-xs">
            <span className="truncate">{label}</span>
            <span className="h-2 rounded bg-[#1b2750]">
        <span className="block h-2 rounded bg-[#7c5cff]" style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
      </span>
            <span className="text-white">{text}</span>
        </div>
    )
}

export function DashboardPage() {
    const [hours, setHours] = useState<number>(24)
    const [data, setData] = useState<Dashboard | null>(null)
    const [error, setError] = useState('')

    useEffect(() => {
        let active = true
        const load = () =>
            request<Dashboard>('/admin/dashboard', { query: { hours } })
                .then((d) => { if (active) { setData(d); setError('') } })
                .catch((e: Error) => { if (active) setError(e.message) })
        setData(null)
        void load()
        const timer = window.setInterval(() => void load(), 30000)
        return () => { active = false; window.clearInterval(timer) }
    }, [hours])

    if (!data) return <p className="py-8 text-sm">{error || 'Đang tải số liệu…'}</p>

    const peak = Math.max(1, ...data.volume)
    const points = data.volume.map((v, i) => `${(i / (data.volume.length - 1)) * 600},${150 - (v / peak) * 140}`).join(' ')
    const intents = Object.entries(data.intents).sort((a, b) => b[1] - a[1])
    const slowest = Math.max(1, ...data.stages.map((s) => s.avgMs))
    const rated = data.positive + data.negative
    const liked = rated ? (data.positive / rated) * 100 : 0
    const change = data.previousTotal
        ? `${(((data.total - data.previousTotal) / data.previousTotal) * 100).toFixed(1)}% so với kỳ trước`
        : 'Kỳ trước chưa có dữ liệu'
    const status = String(data.health.status ?? 'unknown')

    return (
        <div className="space-y-3 rounded-2xl bg-[#080f29] p-4 text-[#c4ceef]">
            <header className="flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h1 className="text-xl font-semibold text-white">Tổng quan hệ thống RAG</h1>
                    <p className="text-xs">
                        Tự cập nhật mỗi 30 giây. Trạng thái:{' '}
                        <span className={status === 'ok' ? 'text-[#34d399]' : 'text-[#fbbf24]'}>{status}</span>
                    </p>
                </div>
                <select aria-label="Khoảng thời gian" value={hours} onChange={(e) => setHours(Number(e.target.value))}
                        className="rounded-lg border border-[#1f2d5c] bg-[#0f1838] px-3 py-2 text-sm text-white">
                    {RANGES.map(([value, label]) => <option key={value} value={value}>{label} qua</option>)}
                </select>
            </header>
            {error && <p className="text-xs text-[#f87171]">Chưa cập nhật được: {error}</p>}

            <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
                <Stat label="Số câu hỏi" value={number(data.total)} note={change} color="#60a5fa" />
                <Stat label="Xử lý thành công" value={percent(data.success, data.total)} note={`${data.fallback} lần fallback`} color="#34d399" />
                <Stat label="Thời gian trung bình" value={time(data.avgLatencyMs)} note={`P95 ${time(data.p95LatencyMs)}`} color="#c084fc" />
                <Stat label="Token" value={number(data.tokensIn + data.tokensOut)} note={`${number(data.tokensOut)} token sinh ra`} color="#fbbf24" />
                <Stat label="Tỷ lệ thích" value={percent(data.positive, rated)} note={`${data.unresolved} câu chờ xử lý`} color="#2dd4bf" />
            </div>

            <div className="grid gap-3 lg:grid-cols-3">
                <Panel title="Thời gian từng bước" className="lg:col-span-2">
                    {data.stages.length === 0 && <p className="text-xs">Chưa có trace trong khoảng này.</p>}
                    {data.stages.map((s) => (
                        <Bar key={s.name} label={STAGES[s.name] ?? s.name} value={s.avgMs} max={slowest}
                             text={`${time(s.avgMs)}, P95 ${time(s.p95Ms)}`} />
                    ))}
                </Panel>
                <Panel title="Điểm truy xuất cao nhất">
                    <p className="text-4xl font-semibold text-white">{data.avgTopScore < 0 ? '—' : data.avgTopScore.toFixed(2)}</p>
                    <p className="mt-2 text-xs">Trung bình trên {data.scoredCount} câu có truy xuất. Đây là điểm của mô hình, không phải độ chính xác.</p>
                </Panel>

                <Panel title="Lượng câu hỏi theo thời gian" className="lg:col-span-2">
                    <svg viewBox="0 0 600 155" className="w-full" role="img" aria-label={`Cao nhất ${peak} câu trong một khoảng`}>
                        <polygon points={`0,150 ${points} 600,150`} fill="#3b82f6" opacity="0.2" />
                        <polyline points={points} fill="none" stroke="#60a5fa" strokeWidth="2" />
                    </svg>
                    <p className="text-xs">Đỉnh: {peak === 1 && data.total === 0 ? 0 : peak} câu trong một khoảng ({hours / 24} giờ)</p>
                </Panel>
                <Panel title="Loại câu hỏi">
                    {intents.length === 0 && <p className="text-xs">Chưa có câu hỏi.</p>}
                    {intents.map(([name, count]) => (
                        <Bar key={name} label={name} value={count} max={data.total} text={percent(count, data.total)} />
                    ))}
                </Panel>

                <Panel title="Phản hồi người dùng">
                    <div className="flex items-center gap-4">
                        <div className="grid h-28 w-28 place-items-center rounded-full"
                             style={{ background: rated ? `conic-gradient(#34d399 ${liked}%, #f87171 0)` : '#1b2750' }}>
                            <div className="grid h-20 w-20 place-items-center rounded-full bg-[#0f1838] text-xl text-white">{rated}</div>
                        </div>
                        <div className="text-xs">
                            <p className="text-[#34d399]">Thích: {data.positive}</p>
                            <p className="text-[#f87171]">Không thích: {data.negative}</p>
                        </div>
                    </div>
                </Panel>
                <Panel title="Lập chỉ mục gần đây" className="lg:col-span-2">
                    {data.runs.length === 0 && <p className="text-xs">Chưa đọc được lượt chạy nào.</p>}
                    {data.runs.slice(0, 4).map((r) => (
                        <div key={r.runId} className="flex justify-between gap-3 border-b border-[#1f2d5c] py-2 text-xs last:border-0">
                            <span>#{r.runId} {r.mode}: thêm {r.added}, sửa {r.updated}, xóa {r.deleted}</span>
                            <span className={r.status === 'FAILED' ? 'text-[#f87171]' : 'text-[#34d399]'}>{r.status}</span>
                        </div>
                    ))}
                </Panel>
            </div>
        </div>
    )
}