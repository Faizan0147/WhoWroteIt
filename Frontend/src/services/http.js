import axios from 'axios'

export const TOKEN_KEY = 'whowroteit_token'

const http = axios.create({ baseURL: '/api/v1' })

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

function friendlyMessage(err) {
  const apiError = err.response?.data?.error
  if (apiError?.message) return apiError.message

  // FastAPI / Pydantic validation (422) uses { detail: [...] }
  const detail = err.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) {
    return detail.map((d) => d.msg).join(' ')
  }

  const status = err.response?.status
  // Vite proxy returns 502/504 HTML when the API on :8000 is down
  if (!err.response) {
    return 'Cannot reach the server. Is the backend running on port 8000?'
  }
  if (status === 502 || status === 503 || status === 504) {
    return 'Backend is not running (or the database is down). Start the API on port 8000, then try again.'
  }
  if (status === 500) {
    return 'Server error. Check the backend terminal for details.'
  }
  return 'Something went wrong.'
}

http.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err.response?.status
    const isLogin = err.config?.url?.includes('/auth/login')

    if (status === 401 && !isLogin) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem('whowroteit_user')
      window.location.href = '/login'
    }

    const apiError = err.response?.data?.error
    const e = new Error(friendlyMessage(err))
    e.code = apiError?.code
    e.status = status
    return Promise.reject(e)
  }
)

export default http
