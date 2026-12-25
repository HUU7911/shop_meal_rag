import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { Alert, Button, Card, Input, Label, TextField } from '@heroui/react'
import { ArrowUpRight } from 'lucide-react'
import { authApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { errorMessage } from '../lib/format'

export function RegisterPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    firstName: '',
    lastName: '',
    username: '',
    email: '',
    password: '',
    birthday: '',
  })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/chat" replace />

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (form.password.length < 6) {
      setError('Mật khẩu cần có ít nhất 6 ký tự.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await authApi.register({
        username: form.username.trim(),
        password: form.password,
        firstName: form.firstName.trim(),
        lastName: form.lastName.trim(),
        email: form.email.trim(),
        birthday: form.birthday || undefined,
      })
      navigate('/login', { replace: true, state: { registered: form.username.trim() } })
    } catch (err) {
      setError(
        errorMessage(err, {
          1004: 'Tên đăng nhập hoặc email này đã được đăng ký.',
          1005: 'Email này đã được đăng ký.',
          9999: 'Không thể tạo tài khoản. Tên đăng nhập có thể đã tồn tại.',
        }),
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden bg-[var(--background)] px-4 py-12">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 left-1/2 h-[420px] w-[620px] -translate-x-1/2 rounded-full opacity-20 blur-[120px]"
        style={{ background: 'radial-gradient(circle, var(--accent), transparent 70%)' }}
      />

      <div className="page-enter relative z-10 w-full max-w-lg space-y-6">
        <div className="flex flex-col items-center text-center">
          <Link to="/chat" className="mb-3 flex items-center gap-2.5 text-xl font-bold tracking-tight no-underline">
            <img src="/chatboticon.png" alt="Shop Meal Assistant Logo" className="h-10 w-10 object-contain" />
            <span>
              Shop Meal <span className="text-[var(--accent)]">Assistant</span>
            </span>
          </Link>
          <h1 className="text-2xl font-semibold tracking-tight">Tạo tài khoản mới</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">Mất chưa đến một phút để bắt đầu trò chuyện.</p>
        </div>

        <Card className="border border-[var(--border)] shadow-lg">
          <Card.Content className="space-y-4 p-6">
            {error && (
              <Alert status="danger">
                <Alert.Indicator />
                <Alert.Content>
                  <Alert.Title>{error}</Alert.Title>
                </Alert.Content>
              </Alert>
            )}

            <form onSubmit={submit} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <TextField isRequired>
                  <Label htmlFor="firstName">Tên</Label>
                  <Input
                    id="firstName"
                    fullWidth
                    variant="secondary"
                    autoComplete="given-name"
                    placeholder="Nguyễn"
                    value={form.firstName}
                    onChange={set('firstName')}
                  />
                </TextField>
                <TextField isRequired>
                  <Label htmlFor="lastName">Họ</Label>
                  <Input
                    id="lastName"
                    fullWidth
                    variant="secondary"
                    autoComplete="family-name"
                    placeholder="An"
                    value={form.lastName}
                    onChange={set('lastName')}
                  />
                </TextField>
              </div>

              <TextField isRequired>
                <Label htmlFor="username">Tên đăng nhập</Label>
                <Input
                  id="username"
                  fullWidth
                  variant="secondary"
                  autoComplete="username"
                  placeholder="username"
                  value={form.username}
                  onChange={set('username')}
                />
              </TextField>

              <TextField isRequired>
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  fullWidth
                  variant="secondary"
                  autoComplete="email"
                  placeholder="you@example.com"
                  value={form.email}
                  onChange={set('email')}
                />
              </TextField>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <TextField isRequired>
                  <Label htmlFor="password">Mật khẩu</Label>
                  <Input
                    id="password"
                    type="password"
                    fullWidth
                    variant="secondary"
                    autoComplete="new-password"
                    placeholder="Tối thiểu 6 ký tự"
                    value={form.password}
                    onChange={set('password')}
                  />
                </TextField>
                <TextField>
                  <Label htmlFor="birthday">Ngày sinh</Label>
                  <Input
                    id="birthday"
                    type="date"
                    fullWidth
                    variant="secondary"
                    value={form.birthday}
                    onChange={set('birthday')}
                  />
                </TextField>
              </div>

              <Button type="submit" variant="primary" fullWidth isDisabled={busy}>
                {busy ? 'Đang tạo tài khoản…' : 'Tạo tài khoản'}
                {!busy && <ArrowUpRight className="h-4 w-4" />}
              </Button>
            </form>
          </Card.Content>
        </Card>

        <p className="text-center text-sm text-[var(--muted)]">
          Đã có tài khoản?{' '}
          <Link to="/login" className="font-medium text-[var(--accent)] hover:underline">
            Đăng nhập
          </Link>
        </p>
      </div>
    </main>
  )
}
