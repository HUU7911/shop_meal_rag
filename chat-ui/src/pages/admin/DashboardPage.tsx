import { useEffect, useState, type ReactNode } from 'react'
import { Card } from '@heroui/react'
import { Activity, Clock3, Coins, Heart, MessageCircle, type LucideIcon } from 'lucide-react'
import { request } from '../../lib/http'

interface Dashboard {
    total: number; previousTotal: number; success: number; fallback: number
    avgLatencyMs: number; p95LatencyMs: number; tokensIn: number; tokensOut: number
    volume: number[]; volumeStart: string; intents: Record<string, number>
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
        <Card className={`border border-[var(--border)] bg-[var(--surface)] p-5 shadow-none ${className}`}>
            <h2 className="mb-3 text-sm font-semibold text-[var(--foreground)]">{title}</h2>
            {children}
        </Card>
    )
}

function Stat({ label, value, note, icon: Icon, tone }: { label: string; value: string; note: string; icon: LucideIcon; tone: string }) {
    return (
        <Card className={`admin-stat motion-card ${tone} border border-[var(--border)] bg-[var(--surface)] p-5 shadow-none`}>
            <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium text-[var(--muted)]">{label}</p>
                <span className="admin-stat-icon grid h-9 w-9 shrink-0 place-items-center rounded-xl"><Icon size={18} aria-hidden="true" /></span>
            </div>
            <p className="mt-3 text-2xl font-semibold text-[var(--foreground)]">{value}</p>
            <p className="mt-2 text-xs text-[var(--muted)]">{note}</p>
        </Card>
    )
}

function Bar({ label, value, max, text }: { label: string; value: number; max: number; text: string }) {
    return (
        <div className="grid grid-cols-[minmax(0,7rem)_minmax(2rem,1fr)_auto] items-center gap-3 py-1 text-xs">
            <span className="truncate">{label}</span>
            <span className="h-2 rounded bg-[var(--surface-secondary)]">
        <span className="block h-2 rounded bg-[var(--admin-accent)]" style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
      </span>
            <span className="text-[var(--foreground)]">{text}</span>
        </div>
    )
}

function VolumeChart({ volume, start, hours }: { volume: number[]; start: string; hours: number }) {
    const [selected, setSelected] = useState<number | null>(null)
    if (!volume.length) return <p className="text-xs text-[var(--muted)]">Chưa có dữ liệu.</p>

    const peak = Math.max(1, ...volume)
    const width = 600 / volume.length
    const x = (index: number) => (index + 0.5) * width
    const y = (value: number) => 150 - (value / peak) * 140
    const points = volume.map((value, index) => `${x(index)},${y(value)}`).join(' ')
    const step = hours * 60 * 60 * 1000 / volume.length
    const format = (timestamp: number) => new Intl.DateTimeFormat('vi-VN', {
        day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
    }).format(new Date(timestamp))
    const label = (index: number) => {
        const from = Date.parse(start) + index * step
        return `${format(from)} – ${format(from + step)}`
    }

    return (
        <div className="relative" onMouseLeave={() => setSelected(null)}>
            {selected !== null && (
                <div role="tooltip" className="tooltip-enter pointer-events-none absolute top-1 z-10 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs shadow-lg"
                     style={{ left: `${Math.max(18, Math.min(82, (selected + 0.5) / volume.length * 100))}%`, transform: 'translateX(-50%)' }}>
                    <p className="whitespace-nowrap text-[var(--muted)]">{label(selected)}</p>
                    <p className="mt-1 font-semibold text-[var(--foreground)]">{number(volume[selected])} câu hỏi</p>
                </div>
            )}
            <svg viewBox="0 0 600 155" className="w-full" role="group" aria-label="Lượng câu hỏi theo từng khoảng thời gian">
                <polygon points={`0,150 ${points} 600,150`} fill="#0f766e" opacity="0.2" />
                <polyline points={points} fill="none" stroke="#0f766e" strokeWidth="2" />
                {selected !== null && <circle cx={x(selected)} cy={y(volume[selected])} r="4" fill="#0f766e" stroke="white" strokeWidth="2" />}
                {volume.map((value, index) => (
                    <rect key={index} x={index * width} y="0" width={width} height="155" fill="transparent"
                          tabIndex={0} role="img" aria-label={`${label(index)}: ${number(value)} câu hỏi`}
                          onMouseEnter={() => setSelected(index)} onFocus={() => setSelected(index)} onBlur={() => setSelected(null)} />
                ))}
            </svg>
            <p className="text-xs">Đỉnh: {Math.max(...volume)} câu trong một khoảng ({hours / volume.length} giờ)</p>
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

    const intents = Object.entries(data.intents).sort((a, b) => b[1] - a[1])
    const slowest = Math.max(1, ...data.stages.map((s) => s.avgMs))
    const rated = data.positive + data.negative
    const liked = rated ? (data.positive / rated) * 100 : 0
    const change = data.previousTotal
        ? `${(((data.total - data.previousTotal) / data.previousTotal) * 100).toFixed(1)}% so với kỳ trước`
        : 'Kỳ trước chưa có dữ liệu'
    const status = String(data.health.status ?? 'unknown')

    return (
        <div className="space-y-5 text-[var(--foreground)]">
            <header className="flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h1 className="text-xl font-semibold text-[var(--foreground)]">Tổng quan hệ thống RAG</h1>
                    <p className="text-xs">
                        Tự cập nhật mỗi 30 giây. Trạng thái:{' '}
                        <span className={status === 'ok' ? 'text-emerald-700 dark:text-emerald-400' : 'text-amber-700 dark:text-amber-400'}>{status}</span>
                    </p>
                </div>
                <select aria-label="Khoảng thời gian" value={hours} onChange={(e) => setHours(Number(e.target.value))}
                        className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm text-[var(--foreground)]">
                    {RANGES.map(([value, label]) => <option key={value} value={value}>{label} qua</option>)}
                </select>
            </header>
            {error && <p className="text-xs text-red-700 dark:text-red-400">Chưa cập nhật được: {error}</p>}

            <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
                <Stat label="Số câu hỏi" value={number(data.total)} note={change} icon={MessageCircle} tone="tone-blue" />
                <Stat label="Xử lý thành công" value={percent(data.success, data.total)} note={`${data.fallback} lần fallback`} icon={Activity} tone="tone-green" />
                <Stat label="Thời gian trung bình" value={time(data.avgLatencyMs)} note={`P95 ${time(data.p95LatencyMs)}`} icon={Clock3} tone="tone-orange" />
                <Stat label="Token" value={number(data.tokensIn + data.tokensOut)} note={`${number(data.tokensOut)} token sinh ra`} icon={Coins} tone="tone-teal" />
                <Stat label="Tỷ lệ thích" value={percent(data.positive, rated)} note={`${data.unresolved} câu chờ xử lý`} icon={Heart} tone="tone-coral" />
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
                    <p className="text-4xl font-semibold text-[var(--foreground)]">{data.avgTopScore < 0 ? '—' : data.avgTopScore.toFixed(2)}</p>
                    <p className="mt-2 text-xs">Trung bình trên {data.scoredCount} câu có truy xuất. Đây là điểm của mô hình, không phải độ chính xác.</p>
                </Panel>

                <Panel title="Lượng câu hỏi theo thời gian" className="lg:col-span-2">
                    <VolumeChart volume={data.volume} start={data.volumeStart} hours={hours} />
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
                             style={{ background: rated ? `conic-gradient(#10b981 ${liked}%, #ef4444 0)` : 'var(--surface-secondary)' }}>
                            <div className="grid h-20 w-20 place-items-center rounded-full bg-[var(--surface)] text-xl text-[var(--foreground)]">{rated}</div>
                        </div>
                        <div className="text-xs">
                            <p className="text-emerald-700 dark:text-emerald-400">Thích: {data.positive}</p>
                            <p className="text-red-700 dark:text-red-400">Không thích: {data.negative}</p>
                        </div>
                    </div>
                </Panel>
                <Panel title="Lập chỉ mục gần đây" className="lg:col-span-2">
                    {data.runs.length === 0 && <p className="text-xs">Chưa đọc được lượt chạy nào.</p>}
                    {data.runs.slice(0, 4).map((r) => (
                        <div key={r.runId} className="flex justify-between gap-3 border-b border-[var(--border)] py-2 text-xs last:border-0">
                            <span>#{r.runId} {r.mode}: thêm {r.added}, sửa {r.updated}, xóa {r.deleted}</span>
                            <span className={r.status === 'FAILED' ? 'text-red-700 dark:text-red-400' : 'text-emerald-700 dark:text-emerald-400'}>{r.status}</span>
                        </div>
                    ))}
                </Panel>
            </div>
        </div>
    )
}
