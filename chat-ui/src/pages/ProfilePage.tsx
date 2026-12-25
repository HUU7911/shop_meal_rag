import { useState, type FormEvent } from 'react'
import { Avatar, Button, Card, Chip, Input, Label, TextField } from '@heroui/react'
import { Save } from 'lucide-react'
import { userApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useUi } from '../context/UiContext'
import { displayName, errorMessage } from '../lib/format'

export function ProfilePage() {
  const { user, refreshUser } = useAuth()
  const { toast } = useUi()
  const [firstName, setFirstName] = useState(user?.firstName ?? '')
  const [lastName, setLastName] = useState(user?.lastName ?? '')
  const [email, setEmail] = useState(user?.email ?? '')
  const [birthday, setBirthday] = useState(user?.birthday ?? '')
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
        birthday: birthday || undefined,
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
    <div className="flex-1 overflow-y-auto px-4 py-8 sm:px-6">
      <div className="page-enter mx-auto max-w-2xl space-y-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--accent)]">SHOP MEAL / PROFILE</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">Hồ sơ cá nhân</h1>
          <p className="mt-1 text-sm text-[var(--muted)]">Cập nhật thông tin tài khoản và mật khẩu đăng nhập.</p>
        </div>

        <Card className="border border-[var(--border)]">
          <Card.Header className="flex flex-row items-center gap-3 border-b border-[var(--separator)] px-6 py-4">
            <Avatar size="md" color="accent" variant="soft">
              <Avatar.Fallback>{displayName(user).charAt(0).toUpperCase()}</Avatar.Fallback>
            </Avatar>
            <div className="min-w-0 flex-1">
              <Card.Title className="text-base">{displayName(user)}</Card.Title>
              <Card.Description>@{user.username}</Card.Description>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {user.roles.map((r) => (
                <Chip key={r.name} size="sm" color="accent" variant="soft">
                  <Chip.Label>{r.name}</Chip.Label>
                </Chip>
              ))}
            </div>
          </Card.Header>

          <Card.Content className="p-6">
            <form onSubmit={submit} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <TextField>
                  <Label htmlFor="firstName">Tên</Label>
                  <Input
                    id="firstName"
                    fullWidth
                    variant="secondary"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                  />
                </TextField>
                <TextField>
                  <Label htmlFor="lastName">Họ</Label>
                  <Input
                    id="lastName"
                    fullWidth
                    variant="secondary"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                  />
                </TextField>
              </div>

              <TextField>
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  fullWidth
                  variant="secondary"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </TextField>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <TextField>
                  <Label htmlFor="birthday">Ngày sinh</Label>
                  <Input
                    id="birthday"
                    type="date"
                    fullWidth
                    variant="secondary"
                    value={birthday}
                    onChange={(e) => setBirthday(e.target.value)}
                  />
                </TextField>
                <TextField>
                  <Label htmlFor="password">Mật khẩu mới</Label>
                  <Input
                    id="password"
                    type="password"
                    fullWidth
                    variant="secondary"
                    autoComplete="new-password"
                    placeholder="Để trống nếu không đổi"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                </TextField>
              </div>

              <div className="pt-2">
                <Button type="submit" variant="primary" isDisabled={busy}>
                  <Save className="h-4 w-4" />
                  {busy ? 'Đang lưu…' : 'Lưu thay đổi'}
                </Button>
              </div>
            </form>
          </Card.Content>
        </Card>
      </div>
    </div>
  )
}
