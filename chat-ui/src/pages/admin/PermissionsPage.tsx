import { useState, type FormEvent } from 'react'
import { Alert, Button, Card, Chip, Input, Label, Spinner, Table, TextField } from '@heroui/react'
import { Plus, Trash2 } from 'lucide-react'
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
    <div className="space-y-6">
      <Card className="border border-[var(--border)]">
        <Card.Header className="border-b border-[var(--separator)] px-6 py-4">
          <Card.Title className="text-base">Thêm quyền mới</Card.Title>
        </Card.Header>
        <Card.Content className="p-6">
          <form onSubmit={create} className="flex flex-col gap-4 sm:flex-row sm:items-end">
            <TextField isRequired className="sm:w-56">
              <Label htmlFor="perm-name">Tên quyền</Label>
              <Input
                id="perm-name"
                fullWidth
                variant="secondary"
                placeholder="VD: READ_USERS"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </TextField>
            <TextField className="flex-1">
              <Label htmlFor="perm-desc">Mô tả</Label>
              <Input
                id="perm-desc"
                fullWidth
                variant="secondary"
                placeholder="Mô tả chức năng của quyền"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </TextField>
            <Button type="submit" variant="primary" isDisabled={busy || !name.trim()}>
              <Plus className="h-4 w-4" />
              Thêm quyền
            </Button>
          </form>
        </Card.Content>
      </Card>

      {loading && !data && (
        <div className="flex items-center gap-2 py-6 text-sm text-[var(--muted)]">
          <Spinner size="sm" />
          <span>Đang tải danh sách quyền…</span>
        </div>
      )}

      {error && (
        <Alert status="danger">
          <Alert.Indicator />
          <Alert.Content>
            <Alert.Title>{error}</Alert.Title>
          </Alert.Content>
        </Alert>
      )}

      {data && data.length === 0 && (
        <p className="py-4 text-sm text-[var(--muted)]">Chưa có quyền nào. Thêm quyền đầu tiên ở trên.</p>
      )}

      {data && data.length > 0 && (
        <Card className="border border-[var(--border)]">
          <Table>
            <Table.ScrollContainer>
              <Table.Content aria-label="Danh sách quyền">
                <Table.Header>
                  <Table.Column isRowHeader>Tên quyền</Table.Column>
                  <Table.Column>Mô tả</Table.Column>
                  <Table.Column className="text-right">Thao tác</Table.Column>
                </Table.Header>
                <Table.Body>
                  {data.map((p) => (
                    <Table.Row key={p.name} id={p.name}>
                      <Table.Cell>
                        <Chip size="sm" variant="soft" color="default">
                          <Chip.Label className="font-mono">{p.name}</Chip.Label>
                        </Chip>
                      </Table.Cell>
                      <Table.Cell className="text-[var(--muted)]">{p.description || '—'}</Table.Cell>
                      <Table.Cell className="text-right">
                        <Button size="sm" variant="danger-soft" onPress={() => void remove(p.name)}>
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
