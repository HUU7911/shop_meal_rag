import { useState, type FormEvent } from 'react'
import { Alert, Button, Card, Checkbox, Chip, Input, Label, Spinner, Table, TextField } from '@heroui/react'
import { Plus, Trash2 } from 'lucide-react'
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

  const toggle = (permission: string, checked: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev)
      if (checked) next.add(permission)
      else next.delete(permission)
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
    <div className="space-y-6">
      <Card className="border border-[var(--border)]">
        <Card.Header className="border-b border-[var(--separator)] px-6 py-4">
          <Card.Title className="text-base">Tạo vai trò mới</Card.Title>
        </Card.Header>
        <Card.Content className="p-6">
          <form onSubmit={create} className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <TextField isRequired>
                <Label htmlFor="role-name">Tên vai trò</Label>
                <Input
                  id="role-name"
                  fullWidth
                  variant="secondary"
                  placeholder="VD: MODERATOR"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </TextField>
              <TextField>
                <Label htmlFor="role-desc">Mô tả</Label>
                <Input
                  id="role-desc"
                  fullWidth
                  variant="secondary"
                  placeholder="Mô tả ngắn gọn về vai trò"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </TextField>
            </div>

            {permissions.data && permissions.data.length > 0 && (
              <div className="space-y-2">
                <Label>Quyền của vai trò</Label>
                <div className="flex flex-wrap gap-3 rounded-xl border border-[var(--separator)] bg-[var(--surface-secondary)] p-3.5">
                  {permissions.data.map((p) => (
                    <Checkbox
                      key={p.name}
                      isSelected={selected.has(p.name)}
                      onChange={(checked) => toggle(p.name, checked)}
                    >
                      <Checkbox.Control>
                        <Checkbox.Indicator />
                      </Checkbox.Control>
                      <Checkbox.Content>
                        <Label className="text-xs font-medium">{p.name}</Label>
                      </Checkbox.Content>
                    </Checkbox>
                  ))}
                </div>
              </div>
            )}

            <Button type="submit" variant="primary" isDisabled={busy || !name.trim()}>
              <Plus className="h-4 w-4" />
              Thêm vai trò
            </Button>
          </form>
        </Card.Content>
      </Card>

      {roles.loading && !roles.data && (
        <div className="flex items-center gap-2 py-6 text-sm text-[var(--muted)]">
          <Spinner size="sm" />
          <span>Đang tải vai trò…</span>
        </div>
      )}

      {roles.error && (
        <Alert status="danger">
          <Alert.Indicator />
          <Alert.Content>
            <Alert.Title>{roles.error}</Alert.Title>
          </Alert.Content>
        </Alert>
      )}

      {roles.data && (
        <Card className="border border-[var(--border)]">
          <Table>
            <Table.ScrollContainer>
              <Table.Content aria-label="Danh sách vai trò">
                <Table.Header>
                  <Table.Column isRowHeader>Vai trò</Table.Column>
                  <Table.Column>Mô tả</Table.Column>
                  <Table.Column>Quyền</Table.Column>
                  <Table.Column className="text-right">Thao tác</Table.Column>
                </Table.Header>
                <Table.Body>
                  {roles.data.map((r) => (
                    <Table.Row key={r.name} id={r.name}>
                      <Table.Cell className="font-semibold">{r.name}</Table.Cell>
                      <Table.Cell className="text-[var(--muted)]">{r.description || '—'}</Table.Cell>
                      <Table.Cell>
                        {r.permissions?.length ? (
                          <div className="flex flex-wrap gap-1">
                            {r.permissions.map((p) => (
                              <Chip key={p.name} size="sm" variant="soft" color="accent">
                                <Chip.Label>{p.name}</Chip.Label>
                              </Chip>
                            ))}
                          </div>
                        ) : (
                          <span className="text-xs text-[var(--muted)]">Chưa có</span>
                        )}
                      </Table.Cell>
                      <Table.Cell className="text-right">
                        <Button size="sm" variant="danger-soft" onPress={() => void remove(r.name)}>
                          <Trash2 className="h-3.5 w-3.5" />
                          Xóa
                        </Button>
                      </Table.Cell>
                    </Table.Row>
                  ))}
                </Table.Body>
              </Table.Content>
            </Table.ScrollContainer>
          </Table>
        </Card>
      )}
    </div>
  )
}
