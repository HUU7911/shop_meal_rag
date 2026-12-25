import { request } from '../lib/http'
import type {
  AuthResult,
  ChatMessage,
  ChatTurn,
  Conversation,
  PageResponse,
  Permission,
  ProfileInput,
  RegisterInput,
  Role,
  User,
} from '../types'

const seg = encodeURIComponent

export const authApi = {
  login: (username: string, password: string) =>
    request<AuthResult>('/auth/login', { method: 'POST', body: { username, password }, auth: false }),
  logout: (token: string) => request<void>('/auth/logout', { method: 'POST', body: { token }, refreshTokenInBody: true }),
  refresh: (token: string) =>
    request<AuthResult>('/auth/refresh', { method: 'POST', body: { token }, auth: false }),
  exchangeGoogleCode: (code: string) =>
    request<AuthResult>('/auth/outbound/identity', { method: 'POST', query: { code }, auth: false }),
  register: (input: RegisterInput) => request<User>('/users/create', { method: 'POST', body: input, auth: false }),
}

export const userApi = {
  me: () => request<User>('/users/myInfor'),
  updateMe: (input: ProfileInput) => request<User>('/users/update', { method: 'PUT', body: input }),
  list: () => request<User[]>('/users'),
  remove: (id: string) => request<void>(`/users/delete/${seg(id)}`, { method: 'DELETE' }),
  setAccess: (id: string, input: { admin: boolean; locked: boolean }) =>
      request<void>(`/admin/users/${seg(id)}/access`, { method: 'PUT', body: input }),
}

export const roleApi = {
  list: () => request<Role[]>('/roles'),
  create: (input: { name: string; description: string; permissions: string[] }) =>
    request<Role>('/roles/create', { method: 'POST', body: input }),
  remove: (name: string) => request<void>(`/roles/delete/${seg(name)}`, { method: 'DELETE' }),
}

export const permissionApi = {
  list: () => request<Permission[]>('/permission'),
  create: (input: Permission) => request<Permission>('/permission/create', { method: 'POST', body: input }),
  remove: (name: string) => request<void>(`/permission/delete/${seg(name)}`, { method: 'DELETE' }),
}

export const conversationApi = {
  list: (page: number, size: number) =>
    request<PageResponse<Conversation>>('/conversations', { query: { page, size } }),
  get: (id: string) => request<Conversation>(`/conversations/${seg(id)}`),
  create: (title?: string) => request<Conversation>('/conversations', { method: 'POST', body: { title } }),
  rename: (id: string, title: string) =>
    request<Conversation>(`/conversations/${seg(id)}`, { method: 'PATCH', body: { title } }),
  remove: (id: string) => request<void>(`/conversations/${seg(id)}`, { method: 'DELETE' }),
  messages: (id: string, page: number, size: number) =>
    request<PageResponse<ChatMessage>>(`/conversations/${seg(id)}/messages`, { query: { page, size } }),
}

export const chatApi = {
  send: (conversationId: string, message: string) =>
    request<ChatTurn>('/chat', { method: 'POST', body: { conversationId, message } }),
}

export const feedbackApi = {
  send: (messageId: string, rating: 'POSITIVE' | 'NEGATIVE') =>
      request<void>(`/messages/${seg(messageId)}/feedback`, { method: 'POST', body: { rating } }),
}

export interface AdminFeedback {
  id: string
  comment?: string
  question: string
  answer: string
  intent?: string
  sources?: string
  trace?: string
  model?: string
  fallbackReason?: string
  latencyMs?: number
}

export const adminApi = {
  feedback: () =>
      request<PageResponse<AdminFeedback>>('/admin/feedback', { query: { size: 50 } }),
  resolve: (id: string) => request<void>(`/admin/feedback/${seg(id)}/resolve`, { method: 'PATCH' }),
}

export interface IngestionRun {
  runId: number
  mode: 'full' | 'incremental'
  status: string
  startedAt?: string
  added: number
  updated: number
  deleted: number
  skipped: number
  error?: string | null
}

export const ingestionApi = {
  list: () => request<IngestionRun[]>('/admin/ingestion/runs'),
  run: (mode: IngestionRun['mode']) =>
      request<IngestionRun>('/admin/ingestion/run', { method: 'POST', query: { mode } }),
}

export interface RagTestResult {
  answer: string
  intent: string
  sources: unknown
  metadata?: { model?: string; retrievalCount?: number; fallback?: string }
  trace: unknown
}

export const ragApi = {
  test: (question: string) =>
      request<RagTestResult>('/admin/rag/test', { method: 'POST', body: { question } }),
}

export interface Faq {
  id: string
  category: string
  question: string
  answer: string
  keywords: string[]
  enabled: boolean
}

export type FaqInput = Omit<Faq, 'id'>

export const faqApi = {
  list: () => request<Faq[]>('/admin/faq'),
  create: (input: FaqInput) => request<Faq>('/admin/faq', { method: 'POST', body: input }),
  update: (id: string, input: FaqInput) =>
      request<Faq>(`/admin/faq/${seg(id)}`, { method: 'PUT', body: input }),
  remove: (id: string) => request<Faq>(`/admin/faq/${seg(id)}`, { method: 'DELETE' }),
}
