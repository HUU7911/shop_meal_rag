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

export function useSpeechInput(onText: (text: string) => void) {
    const [listening, setListening] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const ref = useRef<Recognition | null>(null)
    const onTextRef = useRef(onText)
    onTextRef.current = onText

    // Huỷ hẳn: bỏ luôn kết quả đến muộn, để chữ không rơi sang tin nhắn/cuộc trò chuyện khác.
    const cancel = useCallback(() => {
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

    const start = () => {
        const Ctor = getRecognition()
        if (!Ctor) return
        cancel()
        const rec = new Ctor()
        rec.lang = 'vi-VN'
        rec.interimResults = true
        rec.continuous = false
        rec.onresult = (e) => {
            const transcript = Array.from(e.results, (r) => r[0].transcript).join(' ')
            onTextRef.current(normalizeSpokenPrices(transcript))
        }
        rec.onerror = (e) => {
            if (e.error !== 'aborted') setError(ERRORS[e.error] ?? 'Không nhận diện được giọng nói, bạn thử lại nhé.')
        }
        rec.onend = () => {
            ref.current = null
            setListening(false)
        }
        try {
            rec.start()
            ref.current = rec
            setListening(true)
        } catch {
            setError('Không khởi động được micro, bạn thử lại nhé.')
        }
    }

    return {
        supported: Boolean(getRecognition()),
        listening,
        error,
        start,
        stop: () => ref.current?.stop(),
        cancel,
    }
}