import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Card, Tabs } from '@heroui/react'
import { KeyRound, Shield, ShieldCheck, Users } from 'lucide-react'

export function AdminLayout() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const activeTab = pathname.split('/')[2] || 'users'

  return (
    <div className="flex-1 overflow-y-auto px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-5xl space-y-6">
        <Card className="border border-[var(--border)] bg-[var(--surface)]">
          <Card.Content className="flex flex-col gap-4 p-6 sm:flex-row sm:items-center">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-[var(--accent)]/12 text-[var(--accent)]">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[var(--accent)]">
                SHOP MEAL CONTROL CENTER
              </p>
              <h1 className="mt-0.5 text-2xl font-semibold tracking-tight">Quản trị hệ thống</h1>
              <p className="mt-1 text-sm text-[var(--muted)]">
                Quản lý người dùng, vai trò và quyền truy cập trong một không gian tập trung.
              </p>
            </div>
          </Card.Content>
        </Card>

        <Tabs
          selectedKey={activeTab}
          variant="secondary"
          onSelectionChange={(key) => navigate(`/admin/${String(key)}`)}
        >
          <Tabs.ListContainer>
            <Tabs.List aria-label="Mục quản trị">
              <Tabs.Tab id="dashboard">
                Tổng quan
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="users" className="gap-1.5">
                <Users className="h-4 w-4" />
                Người dùng
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="roles" className="gap-1.5">
                <Shield className="h-4 w-4" />
                Vai trò
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="permissions" className="gap-1.5">
                <KeyRound className="h-4 w-4" />
                Quyền
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="feedback">
                Phản hồi
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="ingestion">
                Lập chỉ mục
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="rag-test">
                Thử nghiệm
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="faq">
                FAQ
                <Tabs.Indicator />
              </Tabs.Tab>
            </Tabs.List>
          </Tabs.ListContainer>
        </Tabs>

        <section>
          <Outlet />
        </section>
      </div>
    </div>
  )
}
