import { consumeGoogleState } from '../lib/google'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Alert, Button, Card, Spinner } from '@heroui/react'
import { authApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { errorMessage } from '../lib/format'

export function GoogleCallbackPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { loginWithToken } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const started = useRef(false)

  useEffect(() => {
    if (started.current) return
    started.current = true
    if (!consumeGoogleState(params.get('state'), sessionStorage)) {
      setError('Phiên đăng nhập Google không hợp lệ. Vui lòng đăng nhập lại.')
      return
    }
    const code = params.get('code')
    if (!code) {
      setError('Google không trả về mã xác thực.')
      return
    }
    authApi
      .exchangeGoogleCode(code)
      .then((r) => loginWithToken(r.token))
      .then(() => navigate('/chat', { replace: true }))
      .catch((e) => setError(errorMessage(e)))
  }, [params, loginWithToken, navigate])

  return (
    <main className="flex min-h-dvh items-center justify-center bg-[var(--background)] px-4">
      <Card className="page-enter w-full max-w-md border border-[var(--border)] shadow-md">
        <Card.Content className="space-y-4 p-6 text-center">
          {error ? (
            <>
              <h1 className="text-lg font-semibold">Đăng nhập Google thất bại</h1>
              <Alert status="danger" className="text-left">
                <Alert.Indicator />
                <Alert.Content>
                  <Alert.Title>{error}</Alert.Title>
                </Alert.Content>
              </Alert>
              <Link to="/login" className="block">
                <Button variant="primary" fullWidth>
                  Quay lại đăng nhập
                </Button>
              </Link>
            </>
          ) : (
            <div className="flex flex-col items-center gap-3 py-6" role="status">
              <Spinner size="lg" color="accent" />
              <p className="text-sm text-[var(--muted)]">Đang xác thực bằng tài khoản Google…</p>
            </div>
          )}
        </Card.Content>
      </Card>
    </main>
  )
}
