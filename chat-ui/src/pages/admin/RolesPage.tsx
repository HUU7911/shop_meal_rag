import { useState, type FormEvent } from 'react'
import { permissionApi, roleApi } from '../../api'
import { useUi } from '../../context/UiContext'
import { useLoad } from '../../hooks/useLoad'
import { errorMessage } from '../../lib/format'

export function RolesPage() {
  const { confirm, toast } = useUi()
  const roles = useLoad(() => roleApi.list())
  const permissions = useLoad(() => permissionApi.list())
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [busy, setBusy] = useState(false)

  const toggle = (permission: string) =>
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(permission)) next.delete(permission)
      else next.add(permission)
      return next
    })

  const create = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      await roleApi.create({ name: name.trim(), description: description.trim(), permissions: [...selected] })
      setName('')
      setDescription('')
      setSelected(new Set())
      toast('Đã thêm vai trò.', 'success')
      await roles.reload()
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  const remove = async (roleName: string) => {
    const ok = await confirm({
      title: 'Xóa vai trò?',
      message: `Vai trò ${roleName} sẽ bị xóa.`,
      confirmLabel: 'Xóa',
      danger: true,
    })
    if (!ok) return
    try {
      await roleApi.remove(roleName)
      toast('Đã xóa vai trò.', 'success')
      await roles.reload()
    } catch (err) {
      toast(errorMessage(err), 'error')
    }
  }

  return (
    <>
      <form onSubmit={create} className="role-form">
        <div className="inline-form">
          <div className="field">
            <label htmlFor="role-name">Tên vai trò</label>
            <input id="role-name" className="input" required value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="field grow">
            <label htmlFor="role-desc">Mô tả</label>
            <input id="role-desc" className="input" value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>
        </div>

        {permissions.data && permissions.data.length > 0 && (
          <fieldset className="perm-picker">
            <legend>Quyền của vai trò</legend>
            {permissions.data.map((p) => (
              <label key={p.name} className="check">
                <input type="checkbox" checked={selected.has(p.name)} onChange={() => toggle(p.name)} />
                {p.name}
              </label>
            ))}
          </fieldset>
        )}

        <button className="btn btn-primary" type="submit" disabled={busy || !name.trim()}>
          Thêm vai trò
        </button>
      </form>

      {roles.loading && !roles.data && <p className="muted">Đang tải…</p>}
      {roles.error && <div className="notice notice-error">{roles.error}</div>}
      {roles.data && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Vai trò</th>
                <th>Mô tả</th>
                <th>Quyền</th>
                <th aria-label="Thao tác" />
              </tr>
            </thead>
            <tbody>
              {roles.data.map((r) => (
                <tr key={r.name}>
                  <td>
                    <strong>{r.name}</strong>
                  </td>
                  <td>{r.description}</td>
                  <td>
                    {r.permissions?.length ? (
                      r.permissions.map((p) => (
                        <span key={p.name} className="chip">
                          {p.name}
                        </span>
                      ))
                    ) : (
                      <span className="muted">Chưa có</span>
                    )}
                  </td>
                  <td className="right">
                    <button className="btn btn-quiet" onClick={() => void remove(r.name)}>
                      Xóa
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
