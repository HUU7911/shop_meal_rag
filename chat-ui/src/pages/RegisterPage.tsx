import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { authApi } from '../api'
import { BrandMark } from '../components/Icons'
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
    birthDate: '',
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
        birthDate: form.birthDate || undefined,
      })
      navigate('/login', { replace: true, state: { registered: form.username.trim() } })
    } catch (err) {
      setError(
        errorMessage(err, {
          1005: 'Email này đã được đăng ký.',
          9999: 'Không thể tạo tài khoản. Tên đăng nhập có thể đã tồn tại.',
        }),
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth">
      <div className="auth-body">
        <span className="brand">
          <BrandMark /> Chatbot AI
        </span>
        <h1>Tạo tài khoản</h1>
        <p className="muted">Mất chưa đến một phút.</p>

        {error && <div className="notice notice-error" role="alert">{error}</div>}

        <form onSubmit={submit}>
          <div className="row">
            <div className="field">
              <label htmlFor="firstName">Tên</label>
              <input id="firstName" className="input" required autoComplete="given-name" value={form.firstName} onChange={set('firstName')} />
            </div>
            <div className="field">
              <label htmlFor="lastName">Họ</label>
              <input id="lastName" className="input" required autoComplete="family-name" value={form.lastName} onChange={set('lastName')} />
            </div>
          </div>
          <div className="field">
            <label htmlFor="username">Tên đăng nhập</label>
            <input id="username" className="input" required autoComplete="username" value={form.username} onChange={set('username')} />
          </div>
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" className="input" type="email" required autoComplete="email" value={form.email} onChange={set('email')} />
          </div>
          <div className="row">
            <div className="field">
              <label htmlFor="password">Mật khẩu</label>
              <input id="password" className="input" type="password" required autoComplete="new-password" value={form.password} onChange={set('password')} />
            </div>
            <div className="field">
              <label htmlFor="birthDate">Ngày sinh</label>
              <input id="birthDate" className="input" type="date" value={form.birthDate} onChange={set('birthDate')} />
            </div>
          </div>
          <button className="btn btn-primary btn-block" type="submit" disabled={busy}>
            {busy ? 'Đang tạo tài khoản…' : 'Tạo tài khoản'}
          </button>
        </form>

        <p className="auth-alt">
          Đã có tài khoản? <Link to="/login">Đăng nhập</Link>
        </p>
      </div>
    </main>
  )
}
