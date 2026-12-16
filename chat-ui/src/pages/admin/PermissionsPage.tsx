import { useState, type FormEvent } from 'react'
import { permissionApi } from '../../api'
import { useUi } from '../../context/UiContext'
import { useLoad } from '../../hooks/useLoad'
import { errorMessage } from '../../lib/format'

export function PermissionsPage() {
  const { confirm, toast } = useUi()
  const { data, error, loading, reload } = useLoad(() => permissionApi.list())
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [busy, setBusy] = useState(false)

  const create = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      await permissionApi.create({ name: name.trim(), description: description.trim() })
      setName('')
      setDescription('')
      toast('Đã thêm quyền.', 'success')
      await reload()
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  const remove = async (permissionName: string) => {
    const ok = await confirm({
      title: 'Xóa quyền?',
      message: `Quyền ${permissionName} sẽ bị gỡ khỏi mọi vai trò.`,
      confirmLabel: 'Xóa',
      danger: true,
    })
    if (!ok) return
    try {
      await permissionApi.remove(permissionName)
      toast('Đã xóa quyền.', 'success')
      await reload()
    } catch (err) {
      toast(errorMessage(err), 'error')
    }
  }

  return (
    <>
      <form className="inline-form" onSubmit={create}>
        <div className="field">
          <label htmlFor="perm-name">Tên quyền</label>
          <input id="perm-name" className="input" required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="field grow">
          <label htmlFor="perm-desc">Mô tả</label>
          <input id="perm-desc" className="input" value={description} onChange={(e) => setDescription(e.target.value)} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={busy || !name.trim()}>
          Thêm quyền
        </button>
      </form>

      {loading && !data && <p className="muted">Đang tải…</p>}
      {error && <div className="notice notice-error">{error}</div>}
      {data && data.length === 0 && <p className="muted">Chưa có quyền nào. Thêm quyền đầu tiên ở trên.</p>}
      {data && data.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Tên quyền</th>
                <th>Mô tả</th>
                <th aria-label="Thao tác" />
              </tr>
            </thead>
            <tbody>
              {data.map((p) => (
                <tr key={p.name}>
                  <td>
                    <code>{p.name}</code>
                  </td>
                  <td>{p.description}</td>
                  <td className="right">
                    <button className="btn btn-quiet" onClick={() => void remove(p.name)}>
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
