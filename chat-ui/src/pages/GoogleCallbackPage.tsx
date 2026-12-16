import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { authApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { errorMessage } from '../lib/format'

export function GoogleCallbackPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { loginWithToken } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const started = useRef(false) // mã code của Google chỉ dùng được một lần (StrictMode chạy effect hai lần)

  useEffect(() => {
    if (started.current) return
    started.current = true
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
    <main className="auth">
      <div className="auth-body">
        {error ? (
          <>
            <h1>Đăng nhập Google thất bại</h1>
            <div className="notice notice-error" role="alert">{error}</div>
            <p className="auth-alt">
              <Link to="/login">Quay lại đăng nhập</Link>
            </p>
          </>
        ) : (
          <p className="muted" role="status">Đang đăng nhập bằng Google…</p>
        )}
      </div>
    </main>
  )
}
