import { useState } from 'react'
import { Button, Card } from '@heroui/react'
import { faqApi, ingestionApi, type Faq, type FaqInput } from '../../api'
import { useUi } from '../../context/UiContext'
import { useLoad } from '../../hooks/useLoad'
import { errorMessage } from '../../lib/format'

const CATEGORIES = ['MENU', 'ORDER', 'DELIVERY', 'PAYMENT', 'RESERVATIONS', 'CATERING', 'SUPPORT']
const EMPTY: FaqInput = { category: 'MENU', question: '', answer: '', keywords: [], enabled: true }
const field = 'w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] p-2 text-sm'

export function FaqPage() {
    const { confirm, toast } = useUi()
    const { data, error, reload } = useLoad(() => faqApi.list())
    const [editing, setEditing] = useState<{ id?: string; form: FaqInput } | null>(null)
    const [keywords, setKeywords] = useState('')
    const [search, setSearch] = useState('')

    const open = (faq?: Faq) => {
        const { id, ...form } = faq ?? { id: undefined, ...EMPTY }
        setEditing({ id, form })
        setKeywords(form.keywords.join(', '))
        window.document.querySelector('[data-faq-top]')?.scrollIntoView()
    }

    const change = (patch: Partial<FaqInput>) =>
        setEditing((e) => e && { ...e, form: { ...e.form, ...patch } })

    const act = async (work: () => Promise<unknown>, done: string) => {
        try {
            await work()
            toast(done, 'success')
            setEditing(null)
            await reload()
        } catch (e) {
            toast(errorMessage(e), 'error')
        }
    }

    const save = () => {
        if (!editing) return
        const input = { ...editing.form, keywords: keywords.split(',').map((k) => k.trim()).filter(Boolean) }
        void act(
            () => (editing.id ? faqApi.update(editing.id, input) : faqApi.create(input)),
            'Đã lưu. Nhớ cập nhật chỉ mục.',
        )
    }

    const remove = async (faq: Faq) => {
        const ok = await confirm({ title: 'Xóa FAQ?', message: faq.question, confirmLabel: 'Xóa', danger: true })
        if (ok) await act(() => faqApi.remove(faq.id), 'Đã xóa. Nhớ cập nhật chỉ mục.')
    }

    const shown = (data ?? []).filter((f) =>
        `${f.question} ${f.category}`.toLowerCase().includes(search.toLowerCase()),
    )

    return (
        <div className="space-y-3" data-faq-top>
            <div className="flex flex-wrap gap-2">
                <Button size="sm" onPress={() => open()}>Thêm FAQ</Button>
                <Button size="sm" variant="secondary"
                        onPress={() => void act(() => ingestionApi.run('incremental'), 'Đã bắt đầu cập nhật chỉ mục.')}>
                    Cập nhật chỉ mục
                </Button>
            </div>

            {editing && (
                <Card className="space-y-2 border border-[var(--accent)] p-4">
                    <select className={field} value={editing.form.category}
                            onChange={(e) => change({ category: e.target.value })}>
                        {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
                    </select>
                    <input className={field} placeholder="Câu hỏi" value={editing.form.question}
                           onChange={(e) => change({ question: e.target.value })} />
                    <textarea className={field} rows={6} placeholder="Câu trả lời" value={editing.form.answer}
                              onChange={(e) => change({ answer: e.target.value })} />
                    <input className={field} placeholder="Từ khóa, cách nhau bằng dấu phẩy" value={keywords}
                           onChange={(e) => setKeywords(e.target.value)} />
                    <label className="flex items-center gap-2 text-sm">
                        <input type="checkbox" checked={editing.form.enabled}
                               onChange={(e) => change({ enabled: e.target.checked })} />
                        Đang sử dụng
                    </label>
                    <div className="flex gap-2">
                        <Button size="sm" onPress={save}
                                isDisabled={!editing.form.question.trim() || !editing.form.answer.trim()}>
                            Lưu
                        </Button>
                        <Button size="sm" variant="secondary" onPress={() => setEditing(null)}>Hủy</Button>
                    </div>
                </Card>
            )}

            <input className={field} placeholder="Tìm theo câu hỏi hoặc nhóm..." value={search}
                   onChange={(e) => setSearch(e.target.value)} />
            {error && <p className="text-[var(--danger)]">{error}</p>}
            {shown.map((f) => (
                <Card key={f.id} className="border border-[var(--border)] p-4 text-sm">
                    <p className="font-semibold">{f.question}</p>
                    <p className="text-[var(--muted)]">{f.category}{!f.enabled && ' · đang ẩn'}</p>
                    <div className="mt-2 flex gap-2">
                        <Button size="sm" variant="secondary" onPress={() => open(f)}>Sửa</Button>
                        <Button size="sm" variant="danger-soft" onPress={() => void remove(f)}>Xóa</Button>
                    </div>
                </Card>
            ))}
        </div>
    )
}