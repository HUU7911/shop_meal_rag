import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Alert, Button, Card, Input, InputGroup, Label, Separator, TextField } from '@heroui/react'
import { ArrowUpRight, Eye, EyeOff, Lock, User as UserIcon } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { errorMessage } from '../lib/format'

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID
const GOOGLE_REDIRECT_URI = import.meta.env.VITE_GOOGLE_REDIRECT_URI

function startGoogleLogin() {
  const params = new URLSearchParams({
    client_id: GOOGLE_CLIENT_ID ?? '',
    redirect_uri: GOOGLE_REDIRECT_URI ?? '',
    response_type: 'code',
    scope: 'openid email profile',
    prompt: 'select_account',
  })

  window.location.href = `https://accounts.google.com/o/oauth2/v2/auth?${params}`
}

interface LocationState {
  from?: string
  registered?: string
}

export function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const state = useLocation().state as LocationState | null

  const [username, setUsername] = useState(state?.registered ?? '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  if (user) {
    return <Navigate to={state?.from ?? '/chat'} replace />
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)

    try {
      await login(username.trim(), password)
      navigate(state?.from ?? '/chat', { replace: true })
    } catch (err) {
      setError(
        errorMessage(err, {
          1005: 'Tên đăng nhập hoặc mật khẩu không đúng.',
        }),
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden bg-[var(--background)] px-4 py-12">
      {/* Subtle Ambient Glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 left-1/2 h-[420px] w-[620px] -translate-x-1/2 rounded-full opacity-20 blur-[120px]"
        style={{ background: 'radial-gradient(circle, var(--accent), transparent 70%)' }}
      />

      <div className="relative z-10 w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <Link to="/chat" className="mb-3 flex items-center gap-2.5 text-xl font-bold tracking-tight no-underline">
            <img src="/chatboticon.png" alt="Shop Meal Assistant Logo" className="h-10 w-10 object-contain" />
            <span>
              Shop Meal <span className="text-[var(--accent)]">Assistant</span>
            </span>
          </Link>
          <h1 className="text-2xl font-semibold tracking-tight">Đăng nhập tài khoản</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Trợ lý AI thông minh cho thực đơn và đơn hàng Shop Meal.
          </p>
        </div>

        <Card className="border border-[var(--border)] shadow-lg">
          <Card.Content className="space-y-4 p-6">
            {state?.registered && (
              <Alert status="success">
                <Alert.Indicator />
                <Alert.Content>
                  <Alert.Title>Tạo tài khoản thành công</Alert.Title>
                  <Alert.Description>Hãy đăng nhập để tiếp tục.</Alert.Description>
                </Alert.Content>
              </Alert>
            )}

            {error && (
              <Alert status="danger">
                <Alert.Indicator />
                <Alert.Content>
                  <Alert.Title>{error}</Alert.Title>
                </Alert.Content>
              </Alert>
            )}

            {GOOGLE_CLIENT_ID && GOOGLE_REDIRECT_URI && (
              <>
                <Button variant="outline" fullWidth onPress={startGoogleLogin}>
                  <svg className="h-4 w-4" viewBox="0 0 48 48" aria-hidden="true">
                    <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.5l6.7-6.7C35.6 2.5 30.3 0 24 0 14.6 0 6.5 5.4 2.5 13.3l7.8 6.1C12.2 13.6 17.6 9.5 24 9.5Z" />
                    <path fill="#4285F4" d="M46 24.5c0-1.6-.2-3.2-.5-4.7H24v9h12.4c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8C43.4 37.8 46 31.7 46 24.5Z" />
                    <path fill="#FBBC05" d="M10.3 28.6a14.5 14.5 0 0 1 0-9.2l-7.8-6.1a24 24 0 0 0 0 21.4l7.8-6.1Z" />
                    <path fill="#34A853" d="M24 48c6.5 0 12-2.1 16-5.7l-7.5-5.8c-2.1 1.4-4.8 2.2-8.5 2.2-6.4 0-11.8-4.1-13.7-9.8l-7.8 6.1C6.5 43.1 14.6 48 24 48Z" />
                  </svg>
                  Tiếp tục với Google
                </Button>

                <div className="flex items-center gap-3">
                  <Separator className="flex-1" />
                  <span className="text-xs uppercase text-[var(--muted)]">hoặc</span>
                  <Separator className="flex-1" />
                </div>
              </>
            )}

            <form onSubmit={submit} className="space-y-4">
              <TextField isRequired>
                <Label htmlFor="login-username">Tên đăng nhập hoặc Email</Label>
                <InputGroup fullWidth variant="secondary">
                  <InputGroup.Prefix>
                    <UserIcon className="h-4 w-4 text-[var(--muted)]" />
                  </InputGroup.Prefix>
                  <InputGroup.Input
                    id="login-username"
                    type="text"
                    placeholder="Nhập tên đăng nhập"
                    autoComplete="username"
                    autoFocus={!state?.registered}
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                  />
                </InputGroup>
              </TextField>

              <TextField isRequired>
                <Label htmlFor="login-password">Mật khẩu</Label>
                <InputGroup fullWidth variant="secondary">
                  <InputGroup.Prefix>
                    <Lock className="h-4 w-4 text-[var(--muted)]" />
                  </InputGroup.Prefix>
                  <InputGroup.Input
                    id="login-password"
                    type={showPassword ? 'text' : 'password'}
                    placeholder="Nhập mật khẩu"
                    autoComplete="current-password"
                    autoFocus={!!state?.registered}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <InputGroup.Suffix>
                    <Button
                      isIconOnly
                      size="sm"
                      variant="ghost"
                      type="button"
                      aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                      className="h-7 w-7 min-w-7"
                      onPress={() => setShowPassword((v) => !v)}
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </Button>
                  </InputGroup.Suffix>
                </InputGroup>
              </TextField>

              <Button type="submit" variant="primary" fullWidth isDisabled={busy}>
                {busy ? 'Đang đăng nhập…' : 'Đăng nhập'}
                {!busy && <ArrowUpRight className="h-4 w-4" />}
              </Button>
            </form>
          </Card.Content>
        </Card>

        <p className="text-center text-sm text-[var(--muted)]">
          Chưa có tài khoản?{' '}
          <Link to="/register" className="font-medium text-[var(--accent)] hover:underline">
            Đăng ký ngay
          </Link>
        </p>
      </div>
    </main>
  )
}
