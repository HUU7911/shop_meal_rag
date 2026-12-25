import { Alert, Button, Card, Chip, Spinner, Table } from '@heroui/react'
import { Trash2 } from 'lucide-react'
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

  const setAccess = async (u: User, admin: boolean, locked: boolean) => {
    const ok = await confirm({
      title: 'Đổi quyền truy cập?',
      message: `@${u.username}: ${admin ? 'quản trị viên' : 'người dùng'}, ${locked ? 'bị khóa' : 'hoạt động'}.`,
      confirmLabel: 'Đồng ý',
      danger: locked || admin,
    })
    if (!ok) return
    try {
      await userApi.setAccess(u.id, { admin, locked })
      toast('Đã cập nhật.', 'success')
      await reload()
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  if (loading && !data) {
    return (
      <div className="flex items-center gap-2 py-8 text-sm text-[var(--muted)]">
        <Spinner size="sm" />
        <span>Đang tải danh sách người dùng…</span>
      </div>
    )
  }

  if (error) {
    return (
      <Alert status="danger">
        <Alert.Indicator />
        <Alert.Content>
          <Alert.Title>{error}</Alert.Title>
        </Alert.Content>
      </Alert>
    )
  }

  return (
    <Card className="border border-[var(--border)]">
      <Table>
        <Table.ScrollContainer>
          <Table.Content aria-label="Danh sách người dùng">
            <Table.Header>
              <Table.Column isRowHeader>Tên đăng nhập</Table.Column>
              <Table.Column>Họ tên</Table.Column>
              <Table.Column>Email</Table.Column>
              <Table.Column>Vai trò</Table.Column>
              <Table.Column className="text-right">Thao tác</Table.Column>
            </Table.Header>
            <Table.Body>
              {(data ?? []).map((u) => (
                <Table.Row key={u.id} id={u.id}>
                  <Table.Cell className="font-medium">@{u.username}</Table.Cell>
                  <Table.Cell>{displayName(u)}</Table.Cell>
                  <Table.Cell className="text-[var(--muted)]">{u.email || '—'}</Table.Cell>
                  <Table.Cell>
                    <div className="flex flex-wrap gap-1">
                      {u.roles.map((r) => (
                        <Chip key={r.name} size="sm" color="accent" variant="soft">
                          <Chip.Label>{r.name}</Chip.Label>
                        </Chip>
                      ))}
                    </div>
                  </Table.Cell>
                  <Table.Cell className="text-right">
                    <div className="flex justify-end gap-1">
                      <Button size="sm" variant="secondary" isDisabled={u.id === me?.id}
                              onPress={() => void setAccess(u, !u.roles.some((r) => r.name === 'ADMIN'), !!u.locked)}>
                        {u.roles.some((r) => r.name === 'ADMIN') ? 'Gỡ admin' : 'Cấp admin'}
                      </Button>
                      <Button size="sm" variant="secondary" isDisabled={u.id === me?.id}
                              onPress={() => void setAccess(u, u.roles.some((r) => r.name === 'ADMIN'), !u.locked)}>
                        {u.locked ? 'Mở khóa' : 'Khóa'}
                      </Button>
                      <Button size="sm" variant="danger-soft" isDisabled={u.id === me?.id}
                              onPress={() => void remove(u)}>
                        Xóa
                      </Button>
                    </div>
                  </Table.Cell>
                </Table.Row>
              ))}
            </Table.Body>
          </Table.Content>
        </Table.ScrollContainer>
      </Table>
    </Card>
  )
}
