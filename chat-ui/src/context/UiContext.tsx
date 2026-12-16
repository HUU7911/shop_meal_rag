import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

type ToastKind = 'info' | 'success' | 'error'
interface Toast {
  id: number
  kind: ToastKind
  message: string
}

export interface ConfirmOptions {
  title: string
  message?: string
  confirmLabel?: string
  danger?: boolean
}

interface UiValue {
  toast: (message: string, kind?: ToastKind) => void
  confirm: (options: ConfirmOptions) => Promise<boolean>
}

const UiContext = createContext<UiValue | null>(null)

export function useUi(): UiValue {
  const ctx = useContext(UiContext)
  if (!ctx) throw new Error('useUi phải nằm trong <UiProvider>')
  return ctx
}

export function UiProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const [pending, setPending] = useState<{ options: ConfirmOptions; resolve: (ok: boolean) => void } | null>(null)
  const seq = useRef(0)

  const toast = useCallback((message: string, kind: ToastKind = 'info') => {
    const id = ++seq.current
    setToasts((prev) => [...prev, { id, kind, message }])
    window.setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 5000)
  }, [])

  const confirm = useCallback(
    (options: ConfirmOptions) => new Promise<boolean>((resolve) => setPending({ options, resolve })),
    [],
  )

  const close = (ok: boolean) => {
    pending?.resolve(ok)
    setPending(null)
  }

  const value = useMemo(() => ({ toast, confirm }), [toast, confirm])

  return (
    <UiContext.Provider value={value}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.kind}`}>
            {t.message}
          </div>
        ))}
      </div>
      {pending && <ConfirmDialog options={pending.options} onClose={close} />}
    </UiContext.Provider>
  )
}

function ConfirmDialog({ options, onClose }: { options: ConfirmOptions; onClose: (ok: boolean) => void }) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby="dialog-title"
      onCancel={(e) => {
        e.preventDefault()
        onClose(false)
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose(false)
      }}
    >
      <div className="dialog-body">
        <h2 id="dialog-title">{options.title}</h2>
        {options.message && <p>{options.message}</p>}
        <div className="dialog-actions">
          <button className="btn" autoFocus onClick={() => onClose(false)}>
            Hủy
          </button>
          <button className={`btn ${options.danger ? 'btn-danger' : 'btn-primary'}`} onClick={() => onClose(true)}>
            {options.confirmLabel ?? 'Xác nhận'}
          </button>
        </div>
      </div>
    </dialog>
  )
}
