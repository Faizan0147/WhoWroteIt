import { api } from './http'

export const login = (username, password) =>
  api('/auth/login', { method: 'POST', body: { username, password } })

export const register = (username, email, password) =>
  api('/auth/register', { method: 'POST', body: { username, email, password } })

// Checked silently on page load: an old token just means "logged out", not a forced redirect
export const me = () => api('/auth/me', { authRedirect: false })

export const listAssignments = () => api('/assignments')

export const getAssignment = (id) => api(`/assignments/${id}`)

export const createAssignment = (body) =>
  api('/assignments', { method: 'POST', body })

export const updateAssignment = (id, body) =>
  api(`/assignments/${id}`, { method: 'PATCH', body })

export const deleteAssignment = (id) =>
  api(`/assignments/${id}`, { method: 'DELETE' })

export const uploadFile = (assignmentId, file) => {
  const form = new FormData()
  form.append('file', file)
  return api(`/assignments/${assignmentId}/submissions`, { method: 'POST', form })
}

export const submissionStatus = (id, opts) =>
  api(`/submissions/${id}/status`, opts)

export const mySubmissions = () => api('/me/submissions')

export const queue = (assignmentId, params = {}) => {
  const q = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') q.set(k, String(v))
  })
  const qs = q.toString()
  return api(`/assignments/${assignmentId}/submissions${qs ? `?${qs}` : ''}`)
}

export const submissionDetail = (id) => api(`/submissions/${id}`)

export const functionDetail = (id) => api(`/functions/${id}`)

export const acceptVerdict = (id, remark) =>
  api(`/submissions/${id}/accept`, { method: 'POST', body: { remark: remark || null } })

export const overrideVerdict =(id, new_verdict, remark) =>
  api(`/submissions/${id}/override`, { method: 'POST', body: { new_verdict, remark } })

export const escalateSubmission = (id, remark) =>
  api(`/submissions/${id}/escalate`, { method: 'POST', body: { remark } })

export const reviewActions = (id) => api(`/submissions/${id}/review-actions`)

/** Poll until Complete or aborted. Never faster than 2s (API rate limit). */
export async function waitUntilComplete(submissionId, { signal, onUpdate } = {}) {
  while (!signal?.aborted) {
    const res = await submissionStatus(submissionId, { signal })
    onUpdate?.(res)
    if (res.state === 'Complete') return res
    await new Promise((r) => setTimeout(r, 2000))
  }
  return null
}
