import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { AlertDialog, Button, Toast, toast as heroToast } from '@heroui/react'

type ToastKind = 'info' | 'success' | 'error'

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
  const [pending, setPending] = useState<{ options: ConfirmOptions; resolve: (ok: boolean) => void } | null>(null)

  const toast = useCallback((message: string, kind: ToastKind = 'info') => {
    if (kind === 'success') {
      heroToast.success(message, { timeout: 4000 })
    } else if (kind === 'error') {
      heroToast.danger(message, { timeout: 5000 })
    } else {
      heroToast.info(message, { timeout: 4000 })
    }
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
      <Toast.Provider placement="bottom end" />
      {children}
      <AlertDialog.Backdrop
        isOpen={pending !== null}
        isDismissable
        onOpenChange={(open) => {
          if (!open && pending) close(false)
        }}
      >
        <AlertDialog.Container placement="center" size="sm">
          <AlertDialog.Dialog>
            {pending && (
              <>
                <AlertDialog.Header>
                  <AlertDialog.Icon status={pending.options.danger ? 'danger' : 'accent'} />
                  <AlertDialog.Heading>{pending.options.title}</AlertDialog.Heading>
                </AlertDialog.Header>
                {pending.options.message && (
                  <AlertDialog.Body>
                    <p className="text-sm text-[var(--muted)]">{pending.options.message}</p>
                  </AlertDialog.Body>
                )}
                <AlertDialog.Footer>
                  <Button variant="secondary" onPress={() => close(false)}>
                    Hủy
                  </Button>
                  <Button
                    variant={pending.options.danger ? 'danger' : 'primary'}
                    onPress={() => close(true)}
                  >
                    {pending.options.confirmLabel ?? 'Xác nhận'}
                  </Button>
                </AlertDialog.Footer>
              </>
            )}
          </AlertDialog.Dialog>
        </AlertDialog.Container>
      </AlertDialog.Backdrop>
    </UiContext.Provider>
  )
}
