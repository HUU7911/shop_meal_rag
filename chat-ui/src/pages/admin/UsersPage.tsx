import { userApi } from '../../api'
import { useAuth } from '../../context/AuthContext'
import { useUi } from '../../context/UiContext'
import { useLoad } from '../../hooks/useLoad'
import { displayName, errorMessage } from '../../lib/format'
import type { User } from '../../types'

export function UsersPage() {
  const { user: me } = useAuth()
  const { confirm, toast } = useUi()
  const { data, error, loading, reload } = useLoad(() => userApi.list())

  const remove = async (u: User) => {
    const ok = await confirm({
      title: 'Xóa người dùng?',
      message: `Tài khoản @${u.username} sẽ bị xóa vĩnh viễn.`,
      confirmLabel: 'Xóa',
      danger: true,
    })
    if (!ok) return
    try {
      await userApi.remove(u.id)
      toast('Đã xóa người dùng.', 'success')
      await reload()
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  if (loading && !data) return <p className="muted">Đang tải…</p>
  if (error) return <div className="notice notice-error">{error}</div>

  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Tên đăng nhập</th>
            <th>Họ tên</th>
            <th>Email</th>
            <th>Vai trò</th>
            <th aria-label="Thao tác" />
          </tr>
        </thead>
        <tbody>
          {data?.map((u) => (
            <tr key={u.id}>
              <td>@{u.username}</td>
              <td>{displayName(u)}</td>
              <td>{u.email}</td>
              <td>
                {u.roles.map((r) => (
                  <span key={r.name} className="chip">
                    {r.name}
                  </span>
                ))}
              </td>
              <td className="right">
                <button className="btn btn-quiet" disabled={u.id === me?.id} onClick={() => void remove(u)}>
                  Xóa
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
