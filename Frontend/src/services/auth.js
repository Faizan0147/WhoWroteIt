import {
  login as apiLogin,
  register as apiRegister,
  me as apiMe,
} from './api'
import { setSession, clearSession, getStoredUser } from './http'

export function getSession() {
  return getStoredUser()
}

export async function loginUser({ username, password }) {
  const data = await apiLogin(username.trim(), password)
  setSession(data)
  return data.user
}

export async function signupUser({ username, email, password }) {
  await apiRegister(username.trim(), email.trim(), password)
  return loginUser({ username, password })
}

/** { user, expired }: expired is true when a saved login was found but is no longer valid. */
export async function restoreSession() {
  if (!localStorage.getItem('whowroteit_token')) return { user: null, expired: false }
  try {
    const user = await apiMe()
    localStorage.setItem('whowroteit_user', JSON.stringify(user))
    return { user, expired: false }
  } catch (err) {
    clearSession()
    return { user: null, expired: err.status === 401 }
  }
}

export function logoutUser() {
  clearSession()
}

export function homeForRole(role) {
  if (role === 'Instructor') return '/assignments'
  if (role === 'Admin') return '/assignments'
  return '/analyze'
}
