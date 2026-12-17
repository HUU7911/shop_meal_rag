import { ApiError } from './http'
import type { Conversation, User } from '../types'

// Mã lỗi lấy từ ErrorCode.java của backend.
const ERROR_MESSAGES: Record<number, string> = {
  1001: 'Dữ liệu gửi lên không hợp lệ.',
  1002: 'Không tìm thấy người dùng.',
  1004: 'Tên đăng nhập hoặc email đã được sử dụng.',
  1005: 'Tài khoản không tồn tại hoặc thông tin không đúng.',
  1006: 'Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.',
  1007: 'Bạn không có quyền thực hiện thao tác này.',
  1008: 'Dữ liệu gửi lên không hợp lệ.',
  1011: 'Tài khoản không tồn tại hoặc thông tin không đúng.',
  1012: 'Không tìm thấy cuộc trò chuyện. Có thể nó đã bị xóa.',
  1013: 'Trợ lý AI đang tạm thời không khả dụng. Hãy thử lại sau ít phút.',
  1015: 'Vai trò không tồn tại.',
}

const FALLBACK = 'Đã có lỗi xảy ra. Vui lòng thử lại.'

export function errorMessage(err: unknown, overrides: Record<number, string> = {}): string {
  if (!(err instanceof ApiError)) return FALLBACK
  if (overrides[err.code]) return overrides[err.code]
  if (ERROR_MESSAGES[err.code]) return ERROR_MESSAGES[err.code]
  if (err.status === 403) return ERROR_MESSAGES[1007]
  return err.message || FALLBACK
}

export const DEFAULT_TITLE = 'New conversation' // tiêu đề mặc định do backend đặt

export function titleOf(c: Pick<Conversation, 'title'> | undefined): string {
  if (!c || c.title === DEFAULT_TITLE) return 'Cuộc trò chuyện mới'
  return c.title
}

export function displayName(u: User): string {
  return [u.firstName, u.lastName].filter(Boolean).join(' ') || u.username
}

export function groupLabel(iso: string): string {
  const startOfToday = new Date()
  startOfToday.setHours(0, 0, 0, 0)
  const t = Date.parse(iso)
  if (t >= startOfToday.getTime()) return 'Hôm nay'
  if (t >= startOfToday.getTime() - 6 * 86_400_000) return '7 ngày qua'
  return 'Trước đó'
}

export const isTemp = (id: string) => id.startsWith('tmp-')
