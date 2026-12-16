import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { authApi, userApi } from '../api'
import { setSessionExpiredHandler, tokenStore } from '../lib/http'
import type { User } from '../types'
import { useUi } from './UiContext'

interface AuthValue {
  user: User | null
  loading: boolean
  isAdmin: boolean
  login: (username: string, password: string) => Promise<void>
  loginWithToken: (token: string) => Promise<void>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth phải nằm trong <AuthProvider>')
  return ctx
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const { toast } = useUi()
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => tokenStore.get() !== null)
  const loggingOut = useRef(false)

  // Khi refresh token thất bại, http.ts gọi handler này.
  useEffect(() => {
    setSessionExpiredHandler(() => {
      setUser(null)
      if (!loggingOut.current) toast('Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.', 'info')
    })
    return () => setSessionExpiredHandler(null)
  }, [toast])

  // Khôi phục phiên từ token đã lưu.
  useEffect(() => {
    if (!tokenStore.get()) {
      setLoading(false)
      return
    }
    let cancelled = false
    userApi
      .me()
      .then((u) => {
        if (!cancelled) setUser(u)
      })
      .catch(() => {
        // Lỗi mạng tạm thời không đồng nghĩa token hết hạn; request layer tự xử lý refresh/expire.
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const loginWithToken = useCallback(async (token: string) => {
    tokenStore.set(token)
    try {
      setUser(await userApi.me())
    } catch (e) {
      tokenStore.clear()
      throw e
    }
  }, [])

  const login = useCallback(
    async (username: string, password: string) => {
      const result = await authApi.login(username, password)
      await loginWithToken(result.token)
    },
    [loginWithToken],
  )

  const logout = useCallback(async () => {
    const token = tokenStore.get()
    loggingOut.current = true
    try {
      if (token) await authApi.logout(token)
    } catch {
      // Dù server từ chối, vẫn xóa phiên ở máy này.
    } finally {
      tokenStore.clear()
      setUser(null)
      loggingOut.current = false
    }
  }, [])

  const refreshUser = useCallback(async () => {
    setUser(await userApi.me())
  }, [])

  const value = useMemo<AuthValue>(
    () => ({
      user,
      loading,
      isAdmin: user?.roles?.some((r) => r.name === 'ADMIN') ?? false,
      login,
      loginWithToken,
      logout,
      refreshUser,
    }),
    [user, loading, login, loginWithToken, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
