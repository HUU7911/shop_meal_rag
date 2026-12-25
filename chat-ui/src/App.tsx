import { lazy, Suspense } from 'react'
import { GOOGLE_CALLBACK } from './lib/google'
import { Navigate, Route, Routes } from 'react-router-dom'
import { RequireAdmin, RequireAuth } from './components/Guards'

const AdminLayout = lazy(() => import('./pages/admin/AdminLayout').then(m => ({ default: m.AdminLayout })))
const PermissionsPage = lazy(() => import('./pages/admin/PermissionsPage').then(m => ({ default: m.PermissionsPage })))
const RolesPage = lazy(() => import('./pages/admin/RolesPage').then(m => ({ default: m.RolesPage })))
const UsersPage = lazy(() => import('./pages/admin/UsersPage').then(m => ({ default: m.UsersPage })))
const ChatPage = lazy(() => import('./pages/ChatPage').then(m => ({ default: m.ChatPage })))
const GoogleCallbackPage = lazy(() => import('./pages/GoogleCallbackPage').then(m => ({ default: m.GoogleCallbackPage })))
const LoginPage = lazy(() => import('./pages/LoginPage').then(m => ({ default: m.LoginPage })))
const ProfilePage = lazy(() => import('./pages/ProfilePage').then(m => ({ default: m.ProfilePage })))
const SettingsPage = lazy(() => import('./pages/SettingsPage').then(m => ({ default: m.SettingsPage })))
const RegisterPage = lazy(() => import('./pages/RegisterPage').then(m => ({ default: m.RegisterPage })))
const FeedbackPage = lazy(() => import('./pages/admin/FeedbackPage').then(m => ({ default: m.FeedbackPage })))
const IngestionPage = lazy(() => import('./pages/admin/IngestionPage').then(m => ({ default: m.IngestionPage })))
const RagTestPage = lazy(() => import('./pages/admin/RagTestPage').then(m => ({ default: m.RagTestPage })))
const FaqPage = lazy(() => import('./pages/admin/FaqPage').then(m => ({ default: m.FaqPage })))
const DashboardPage = lazy(() => import('./pages/admin/DashboardPage').then(m => ({ default: m.DashboardPage })))

export default function App() {
  return (
      <Suspense fallback={<div className="flex h-dvh items-center justify-center bg-[#080f22] text-white">Đang tải...</div>}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path={GOOGLE_CALLBACK} element={<GoogleCallbackPage />} />

          <Route element={<RequireAuth />}>
            <Route path="/chat/:conversationId?" element={<ChatPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/settings" element={<SettingsPage />} />

            <Route path="/admin" element={<RequireAdmin><AdminLayout /></RequireAdmin>}>
              <Route index element={<Navigate to="dashboard" replace />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="users" element={<UsersPage />} />
              <Route path="roles" element={<RolesPage />} />
              <Route path="permissions" element={<PermissionsPage />} />
              <Route path="feedback" element={<FeedbackPage />} />
              <Route path="ingestion" element={<IngestionPage />} />
              <Route path="rag-test" element={<RagTestPage />} />
              <Route path="faq" element={<FaqPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/chat" replace />} />
        </Routes>
      </Suspense>
  )
}
