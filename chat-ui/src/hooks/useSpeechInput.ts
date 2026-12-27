import { useCallback, useEffect, useRef, useState } from 'react'
import { normalizeSpokenPrices } from '../lib/speechText'

// TypeScript chưa khai báo sẵn Web Speech API.
interface Recognition {
    lang: string
    interimResults: boolean
    continuous: boolean
    onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
    onerror: ((e: { error: string }) => void) | null
    onend: (() => void) | null
    start: () => void
    stop: () => void
    abort: () => void
}

type SpeechWindow = Window & {
    SpeechRecognition?: new () => Recognition
    webkitSpeechRecognition?: new () => Recognition
}

const getRecognition = () => {
    if (typeof window === 'undefined') return undefined
    const w = window as SpeechWindow
    return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

const ERRORS: Record<string, string> = {
    'not-allowed': 'Chưa được phép dùng micro. Hãy cấp quyền trong trình duyệt (cần HTTPS hoặc localhost).',
    'service-not-allowed': 'Trình duyệt đang chặn dịch vụ nhận diện giọng nói.',
    'audio-capture': 'Không tìm thấy micro trên thiết bị.',
    'no-speech': 'Mình chưa nghe thấy gì, bạn thử nói lại nhé.',
    'language-not-supported': 'Trình duyệt này chưa hỗ trợ nhận diện tiếng Việt.',
    network: 'Lỗi mạng khi nhận diện giọng nói.',
}

export function useSpeechInput(onText: (text: string) => void, onDone: (text: string) => void) {
    const [listening, setListening] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const ref = useRef<Recognition | null>(null)
    const holding = useRef(false)
    const timer = useRef<number | undefined>(undefined)
    const handlers = useRef({ onText, onDone })
    handlers.current = { onText, onDone }

    // Huỷ hẳn: bỏ luôn kết quả đến muộn, không gửi gì.
    const cancel = useCallback(() => {
        holding.current = false
        window.clearTimeout(timer.current)
        const rec = ref.current
        ref.current = null
        if (rec) {
            rec.onresult = rec.onerror = rec.onend = null
            rec.abort()
        }
        setListening(false)
        setError(null)
    }, [])

    useEffect(() => cancel, [cancel])

    const finish = (spoken: string) => {
        cancel()
        if (spoken) handlers.current.onDone(spoken)
    }

    // Trình duyệt tự ngắt khi người nói ngừng lâu; còn giữ nút thì mở phiên mới và nối tiếp.
    const listen = (before: string) => {
        const Ctor = getRecognition()
        if (!Ctor) return
        const rec = new Ctor()
        let heard = before
        rec.lang = 'vi-VN'
        rec.interimResults = true
        rec.continuous = false
        rec.onresult = (e) => {
            const transcript = Array.from(e.results, (r) => r[0].transcript).join(' ')
            heard = normalizeSpokenPrices(`${before} ${transcript}`)
            handlers.current.onText(heard)
        }
        rec.onerror = (e) => {
            if (e.error === 'no-speech' && (holding.current || heard)) return // onend xử lý tiếp
            cancel()
            if (e.error !== 'aborted') setError(ERRORS[e.error] ?? 'Không nhận diện được giọng nói, bạn thử lại nhé.')
        }
        rec.onend = () => {
            ref.current = null
            if (holding.current) listen(heard)
            else finish(heard)
        }
        try {
            rec.start()
            ref.current = rec
            setListening(true)
        } catch {
            cancel()
            setError('Không khởi động được micro, bạn thử lại nhé.')
        }
    }

    const start = () => {
        cancel()
        holding.current = true
        listen('')
    }

    // Thả nút: chờ trình duyệt trả kết quả cuối rồi mới gửi.
    const release = () => {
        if (!holding.current) return
        holding.current = false
        const rec = ref.current
        if (!rec) return
        rec.stop()
        // Phòng trường hợp trình duyệt không phát sự kiện kết thúc: huỷ, chữ vẫn nằm trong ô nhập.
        timer.current = window.setTimeout(cancel, 4000)
    }

    return { supported: Boolean(getRecognition()), listening, error, start, release, cancel }
}