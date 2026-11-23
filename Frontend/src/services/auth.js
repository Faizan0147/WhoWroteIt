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

export async function restoreSession() {
  if (!localStorage.getItem('whowroteit_token')) return null
  try {
    const user = await apiMe()
    localStorage.setItem('whowroteit_user', JSON.stringify(user))
    return user
  } catch {
    clearSession()
    return null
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
