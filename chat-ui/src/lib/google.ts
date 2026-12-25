export const GOOGLE_CALLBACK = '/authenticate'
const STATE_KEY = 'chatbot-ai.google-state'

export function googleConfig(clientId: string | undefined, redirectUri: string | undefined, origin: string) {
  const id = clientId?.trim()
  const uri = redirectUri?.trim()
  if (!id || !/^\d+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com$/.test(id)) return null
  if (uri !== origin + GOOGLE_CALLBACK) return null
  return { client_id: id, redirect_uri: uri }
}

export function googleLoginUrl(config: NonNullable<ReturnType<typeof googleConfig>>, storage: Storage) {
  const state = crypto.randomUUID()
  storage.setItem(STATE_KEY, state)
  const params = new URLSearchParams({
    ...config,
    state,
    response_type: 'code',
    scope: 'openid email profile',
    prompt: 'select_account',
  })
  return 'https://accounts.google.com/o/oauth2/v2/auth?' + params
}

export function consumeGoogleState(state: string | null, storage: Storage) {
  const expected = storage.getItem(STATE_KEY)
  storage.removeItem(STATE_KEY)
  return !!expected && state === expected
}
