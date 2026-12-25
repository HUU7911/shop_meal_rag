// Các kiểu dữ liệu bám theo DTO của backend (ApiResponse, PageResponse, ...).

export interface ApiResponse<T> {
  code: number
  message?: string
  results?: T
}

export interface PageResponse<T> {
  currentPage: number
  pageSize: number
  totalPage: number
  totalElements: number
  data: T[]
}

export type MessageRole = 'USER' | 'ASSISTANT' | 'SYSTEM'
export type MessageStatus = 'PENDING' | 'COMPLETED' | 'FAILED'

export interface ChatSource {
  type: string
  id: string
  title: string
  snippet?: string | null
  url?: string | null
  score?: number | null
}

export interface ChatMessage {
  id: string
  conversationId: string
  role: MessageRole
  content: string
  status: MessageStatus
  createdDate: string
  sources?: ChatSource[] | null
}

export interface Conversation {
  id: string
  userId: string
  title: string
  model: string
  createdDate: string
  modifiedDate: string
}

export interface ChatTurn {
  conversationId: string
  userMessage: ChatMessage
  assistantMessage: ChatMessage
}

export interface Permission {
  name: string
  description: string
}

export interface Role {
  name: string
  description: string
  permissions: Permission[]
}

export interface User {
  id: string
  username: string
  firstName: string | null
  lastName: string | null
  email: string | null
  birthday: string | null
  roles: Role[]
  locked?: boolean | null
}

export interface AuthResult {
  token: string
  authenticated: boolean
}

export interface RegisterInput {
  username: string
  password: string
  firstName: string
  lastName: string
  email: string
  birthday?: string
}

export interface ProfileInput {
  firstName?: string
  lastName?: string
  email?: string
  birthday?: string
  password?: string
}
