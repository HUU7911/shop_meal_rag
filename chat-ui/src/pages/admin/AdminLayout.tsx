import { NavLink, Outlet } from 'react-router-dom'

export function AdminLayout() {
  return (
    <div className="page admin-page">
      <div className="page-inner admin-inner">
        <header className="admin-hero">
          <div className="admin-hero-icon">✦</div>
          <div>
            <p className="admin-eyebrow">HUUMODAI CONTROL CENTER</p>
            <h1>Quản trị hệ thống</h1>
            <p className="admin-description">Quản lý người dùng, vai trò và quyền truy cập trong một không gian tập trung.</p>
          </div>
        </header>

        <nav className="tabs admin-tabs" aria-label="Mục quản trị">
          <NavLink to="users">♙ <span>Người dùng</span></NavLink>
          <NavLink to="roles">◇ <span>Vai trò</span></NavLink>
          <NavLink to="permissions">⌘ <span>Quyền</span></NavLink>
        </nav>

        <section className="admin-content">
          <Outlet />
        </section>
      </div>
    </div>
  )
}
