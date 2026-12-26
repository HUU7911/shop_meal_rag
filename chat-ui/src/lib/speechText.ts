// Trình duyệt có thể chép giá thành chữ ("năm mươi nghìn"), trong khi bộ lọc giá ở backend
// (query_processor.py) chỉ đọc chữ số. Chỉ đổi số khi ngữ cảnh chắc chắn là giá tiền,
// để tên món như "ba chỉ", "chè ba màu" được giữ nguyên.

const DIGITS: Record<string, number> = {
    một: 1, mốt: 1, hai: 2, ba: 3, bốn: 4, tư: 4, năm: 5, lăm: 5, nhăm: 5, sáu: 6, bảy: 7, bẩy: 7, tám: 8, chín: 9,
}
const NUMBER_WORDS = new Set([...Object.keys(DIGITS), 'mười', 'mươi', 'chục', 'trăm', 'linh', 'lẻ', 'hăm'])
const MONEY_UNITS = new Set(['nghìn', 'ngàn', 'triệu'])
const COMPARATORS = /(?:^| )(?:dưới|trên|tối đa|tối thiểu|không quá|ít nhất)$/

const D = '(một|hai|ba|bốn|tư|năm|sáu|bảy|bẩy|tám|chín)'
const LAST = '(một|mốt|hai|ba|bốn|tư|năm|lăm|nhăm|sáu|bảy|bẩy|tám|chín)'
// "hai mươi lăm", "hai lăm", "hăm lăm", "mười lăm", "năm chục"
const TENS = `(?:(?:${D} (?:mươi|chục)|mười|hăm)(?: ${LAST})?|${D} ${LAST})`
const UNDER_1000 = new RegExp(`^(?:(?:${D} trăm(?: (?:(?:linh|lẻ) ${D}|${TENS}))?)|${TENS}|${D})$`)

function parseNumber(words: string[]): number | null {
    if (!UNDER_1000.test(words.join(' '))) return null
    let total = 0
    let digit: number | null = null
    for (const w of words) {
        if (w === 'trăm') { total += (digit ?? 1) * 100; digit = null }
        else if (w === 'mươi' || w === 'chục') { total += (digit ?? 1) * 10; digit = null }
        else if (w === 'mười') total += 10
        else if (w === 'hăm') total += 20
        else if (w !== 'linh' && w !== 'lẻ') {
            if (digit !== null) total += digit * 10 // "ba lăm" = 35
            digit = DIGITS[w]
        }
    }
    return total + (digit ?? 0)
}

export function normalizeSpokenPrices(input: string): string {
    const tokens = input.normalize('NFC').trim().split(/\s+/)
    const lower = tokens.map((t) => t.toLowerCase())
    const bare = (i: number) => lower[i]?.replace(/[.,?!]+$/, '')
    const out: string[] = []

    for (let i = 0; i < tokens.length; ) {
        let end = i
        while (NUMBER_WORDS.has(lower[end])) end++
        if (end === i) {
            out.push(tokens[i++])
            continue
        }

        const run = lower.slice(i, end)
        const value = parseNumber(run)
        const before = lower.slice(Math.max(0, i - 2), i).join(' ')
        // "từ hai mươi đến năm mươi nghìn": số đầu dùng chung đơn vị với số sau
        let next = end + 1
        while (NUMBER_WORDS.has(lower[next]) || /^\d+$/.test(lower[next] ?? '')) next++
        const isRangeStart =
            lower[i - 1] === 'từ' && ['đến', 'tới'].includes(lower[end]) && MONEY_UNITS.has(bare(next))
        const isPrice =
            MONEY_UNITS.has(bare(end)) ||
            isRangeStart ||
            (COMPARATORS.test(before) && run.some((w) => w === 'mươi' || w === 'chục'))

        // Không đọc được trọn cụm thì giữ nguyên, tránh đổi nửa vời ra giá sai.
        if (isPrice && value !== null) out.push(String(value))
        else out.push(...tokens.slice(i, end))
        i = end
    }
    return out.join(' ')
}