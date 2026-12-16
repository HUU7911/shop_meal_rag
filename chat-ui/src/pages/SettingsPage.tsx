import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { displayName } from '../lib/format'

export function SettingsPage() {
  const { user, isAdmin, logout } = useAuth()
  const { theme, setTheme } = useTheme()
  const navigate = useNavigate()

  const signOut = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <main className="page settings-page">
      <div className="page-inner settings-inner">
        <div className="settings-heading">
          <div>
            <p className="settings-eyebrow">HUUMODAI / PREFERENCES</p>
            <h1>Cài đặt</h1>
            <p className="muted">Tùy chỉnh trải nghiệm và quản lý tài khoản của bạn.</p>
          </div>
          <span className="settings-heading-icon">⚙</span>
        </div>

        <section className="settings-card">
          <div className="settings-section-title">
            <span className="settings-icon">◐</span>
            <div><h2>Giao diện</h2><p>Chọn chế độ hiển thị phù hợp với bạn.</p></div>
          </div>
          <div className="theme-options" role="group" aria-label="Chọn giao diện">
            <button className={`theme-option ${theme === 'light' ? 'selected' : ''}`} onClick={() => setTheme('light')} aria-pressed={theme === 'light'}>
              <span className="theme-preview theme-preview-light"><i /><i /><i /></span>
              <span><strong>Giao diện sáng</strong><small>Nền sáng, dễ nhìn ban ngày</small></span>
              <span className="theme-radio" />
            </button>
            <button className={`theme-option ${theme === 'dark' ? 'selected' : ''}`} onClick={() => setTheme('dark')} aria-pressed={theme === 'dark'}>
              <span className="theme-preview theme-preview-dark"><i /><i /><i /></span>
              <span><strong>Giao diện tối</strong><small>Giảm độ sáng khi sử dụng ban đêm</small></span>
              <span className="theme-radio" />
            </button>
          </div>
        </section>

        <section className="settings-card">
          <div className="settings-section-title">
            <span className="settings-icon">♙</span>
            <div><h2>Tài khoản</h2><p>Thông tin phiên đăng nhập hiện tại.</p></div>
          </div>
          <div className="account-summary">
            <span className="settings-avatar">{displayName(user!).charAt(0).toUpperCase()}</span>
            <div className="account-details"><strong>{displayName(user!)}</strong><span>@{user?.username}</span></div>
            <span className="session-status"><i /> Đang đăng nhập</span>
          </div>
          <div className="settings-actions">
            <Link className="settings-action secondary" to="/profile">Chỉnh sửa hồ sơ <span>↗</span></Link>
            {isAdmin && <Link className="settings-action secondary" to="/admin">Khu vực quản trị <span>↗</span></Link>}
            <button className="settings-action danger" onClick={() => void signOut()}>Đăng xuất <span>⇥</span></button>
          </div>
        </section>

        {isAdmin && (
          <section className="settings-admin-note">
            <span>✦</span><div><strong>Bạn đang sử dụng tài khoản quản trị</strong><p>Quản lý người dùng, vai trò và quyền truy cập tại khu vực quản trị.</p></div>
            <Link to="/admin">Mở quản trị →</Link>
          </section>
        )}
      </div>
    </main>
  )
}
