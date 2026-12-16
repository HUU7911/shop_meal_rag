import { useState, type FormEvent } from 'react'
import { userApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useUi } from '../context/UiContext'
import { errorMessage } from '../lib/format'

export function ProfilePage() {
  const { user, refreshUser } = useAuth()
  const { toast } = useUi()
  const [firstName, setFirstName] = useState(user?.firstName ?? '')
  const [lastName, setLastName] = useState(user?.lastName ?? '')
  const [email, setEmail] = useState(user?.email ?? '')
  const [birthDate, setBirthDate] = useState(user?.birthDate ?? '')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)

  if (!user) return null

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      await userApi.updateMe({
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        email: email.trim(),
        birthDate: birthDate || undefined,
        password: password || undefined,
      })
      await refreshUser()
      setPassword('')
      toast('Đã lưu thay đổi.', 'success')
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <div className="page-inner narrow">
        <h1>Hồ sơ</h1>
        <p className="muted">
          Tên đăng nhập: <strong>@{user.username}</strong>
          {user.roles.length > 0 && (
            <>
              {' '}
              {user.roles.map((r) => (
                <span key={r.name} className="chip">
                  {r.name}
                </span>
              ))}
            </>
          )}
        </p>

        <form onSubmit={submit}>
          <div className="row">
            <div className="field">
              <label htmlFor="firstName">Tên</label>
              <input id="firstName" className="input" value={firstName} onChange={(e) => setFirstName(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="lastName">Họ</label>
              <input id="lastName" className="input" value={lastName} onChange={(e) => setLastName(e.target.value)} />
            </div>
          </div>
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="row">
            <div className="field">
              <label htmlFor="birthDate">Ngày sinh</label>
              <input id="birthDate" className="input" type="date" value={birthDate} onChange={(e) => setBirthDate(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="password">Mật khẩu mới</label>
              <input
                id="password"
                className="input"
                type="password"
                autoComplete="new-password"
                placeholder="Để trống nếu không đổi"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
          </div>
          <button className="btn btn-primary" type="submit" disabled={busy}>
            {busy ? 'Đang lưu…' : 'Lưu thay đổi'}
          </button>
        </form>
      </div>
    </div>
  )
}
