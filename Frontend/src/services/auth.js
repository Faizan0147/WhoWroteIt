import http, { TOKEN_KEY } from './http'

const USER_KEY = 'whowroteit_user'

export function getSession() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY)) || null
  } catch {
    return null
  }
}

export async function loginUser({ username, password }) {
  const { data } = await http.post('/auth/login', { username: username.trim(), password })
  localStorage.setItem(TOKEN_KEY, data.access_token)
  localStorage.setItem(USER_KEY, JSON.stringify(data.user))
  return data.user
}

export async function signupUser({ username, email, password }) {
  await http.post('/auth/register', {
    username: username.trim(),
    email: email.trim(),
    password,
  })
  return loginUser({ username, password }) // register returns no token, so log in right after
}

export function logoutUser() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}