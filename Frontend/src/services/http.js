const BASE = import.meta.env.VITE_API_URL ?? '/api/v1'

export const TOKEN_KEY = 'whowroteit_token'
export const TOKEN_EXPIRES_KEY = 'whowroteit_token_expires'
export const USER_KEY = 'whowroteit_user'

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setSession(tokenResponse) {
  localStorage.setItem(TOKEN_KEY, tokenResponse.access_token)
  localStorage.setItem(
    TOKEN_EXPIRES_KEY,
    String(Date.now() + tokenResponse.expires_in * 1000)
  )
  localStorage.setItem(USER_KEY, JSON.stringify(tokenResponse.user))
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(TOKEN_EXPIRES_KEY)
  localStorage.removeItem(USER_KEY)
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY)) || null
  } catch {
    return null
  }
}

/** Shared API client — relative URLs via Vite proxy; never invent response data. */
export async function api(path, { method = 'GET', body, form, signal, retry429 = true, authRedirect = true } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let payload
  if (form) {
    payload = form
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  let res
  try {
    res = await fetch(BASE + path, { method, headers, body: payload, signal })
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw new ApiError(0, 'NETWORK_ERROR', 'Cannot reach the server. Check your connection and try again.')
  }

  if (res.status === 204) return null

  if (res.status === 429 && retry429) {
    const wait = Number(res.headers.get('Retry-After') ?? 5)
    await new Promise((r) => setTimeout(r, wait * 1000))
    return api(path, { method, body, form, signal, retry429: false, authRedirect })
  }

  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const code = data?.error?.code ?? 'HTTP_ERROR'
    let message = data?.error?.message ?? 'Something went wrong. Please try again.'
    if (res.status === 429) message = 'You are doing that too often. Please wait a moment and try again.'
    if (res.status >= 500) message = 'The server ran into a problem. Please try again in a moment.'
    if (res.status === 401 && token && authRedirect && !path.startsWith('/auth/login')) {
      clearSession()
      window.location.assign('/login?expired=1')
    }
    throw new ApiError(res.status, code, message)
  }
  return data
}

export default { api, getToken, setSession, clearSession, getStoredUser, ApiError }
