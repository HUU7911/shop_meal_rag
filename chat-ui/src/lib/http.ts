import type { ApiResponse, AuthResult } from '../types'

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8080/api/v1'
const TOKEN_KEY = 'chatbot-ai.token'

// Backend trả code 1006 (UNAUTHENTICATED) khi token thiếu/hết hạn.
// Code 1002 (UNAUTHORIZED) cũng là HTTP 401 nhưng nghĩa là "không đủ quyền",
// nên KHÔNG được coi là phiên hết hạn.
const CODE_OK = 1000
const CODE_UNAUTHENTICATED = 1006

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  code: number
  status: number
  constructor(code: number, message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

let onSessionExpired: (() => void) | null = null
export function setSessionExpiredHandler(handler: (() => void) | null) {
  onSessionExpired = handler
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  query?: Record<string, string | number | undefined>
  /** Mặc định true: gắn Authorization và tự refresh khi gặp 401. */
  auth?: boolean
  /** Đồng bộ token trong body với JWT mới sau khi refresh (dùng cho /auth/logout). */
  refreshTokenInBody?: boolean
}

interface RawResult<T> {
  res: Response
  json: ApiResponse<T> | null
}

async function send<T>(path: string, opts: RequestOptions, token: string | null): Promise<RawResult<T>> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(opts.query ?? {})) {
    if (value !== undefined) params.set(key, String(value))
  }
  const qs = params.toString()
  const url = BASE_URL + path + (qs ? `?${qs}` : '')

  const headers: Record<string, string> = {}
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers['Authorization'] = `Bearer ${token}`

  let res: Response
  try {
    res = await fetch(url, {
      method: opts.method ?? 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'Không thể kết nối tới máy chủ. Hãy kiểm tra mạng hoặc backend.', 0)
  }

  let json: ApiResponse<T> | null = null
  try {
    json = (await res.json()) as ApiResponse<T>
  } catch {
    json = null // 204 / body rỗng / không phải JSON
  }
  return { res, json }
}

// Nhiều request cùng gặp 401 chỉ thực hiện một lần refresh.
let refreshing: Promise<string | null> | null = null

function refreshSession(): Promise<string | null> {
  if (!refreshing) {
    refreshing = (async () => {
      const current = tokenStore.get()
      if (!current) return null
      try {
        const { res, json } = await send<AuthResult>(
          '/auth/refresh',
          { method: 'POST', body: { token: current } },
          null,
        )
        const next = json?.results?.token
        if (res.ok && json?.code === CODE_OK && json.results?.authenticated && next) {
          tokenStore.set(next)
          return next
        }
        return null
      } catch {
        return null
      }
    })().finally(() => {
      refreshing = null
    })
  }
  return refreshing
}

function isSessionExpired(res: Response, json: ApiResponse<unknown> | null) {
  return res.status === 401 && json?.code === CODE_UNAUTHENTICATED
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const auth = opts.auth ?? true
  const failedToken = auth ? tokenStore.get() : null
  let { res, json } = await send<T>(path, opts, failedToken)

  if (auth && isSessionExpired(res, json)) {
    // Nếu request cũ trả 401 sau khi request khác đã refresh, dùng JWT mới
    // hiện có thay vì xoay vòng token thêm một lần nữa.
    let nextToken = tokenStore.get()
    if (nextToken === failedToken) nextToken = await refreshSession()
    if (!nextToken) {
      // Một request đồng thời có thể đã refresh thành công. Chỉ kết thúc phiên
      // nếu token lưu hiện tại vẫn là token đã bị backend từ chối.
      if (tokenStore.get() === failedToken) {
        tokenStore.clear()
        onSessionExpired?.()
      }
      throw new ApiError(CODE_UNAUTHENTICATED, 'Phiên đăng nhập đã hết hạn', 401)
    }

    const retryOptions = opts.refreshTokenInBody && opts.body && typeof opts.body === 'object'
      ? { ...opts, body: { ...(opts.body as Record<string, unknown>), token: nextToken } }
      : opts
    ;({ res, json } = await send<T>(path, retryOptions, nextToken))

    if (isSessionExpired(res, json)) {
      if (tokenStore.get() === nextToken) tokenStore.clear()
      onSessionExpired?.()
      throw new ApiError(CODE_UNAUTHENTICATED, 'Phiên đăng nhập đã hết hạn', 401)
    }
  }

  if (!res.ok || (json && json.code !== CODE_OK)) {
    throw new ApiError(json?.code ?? res.status, json?.message ?? res.statusText, res.status)
  }
  return json?.results as T
}
