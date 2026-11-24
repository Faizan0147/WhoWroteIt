import { Link, Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/authcontext'

// Where each role can go instead when it opens a page meant for another role
const HOME = {
  Student: ['/analyze', 'Go to Upload'],
  Instructor: ['/assignments', 'Go to Assignments'],
  Admin: ['/admin/users', 'Go to Users'],
}

export default function ProtectedRoute({ children, roles }) {
  const { user, ready, expired } = useAuth()
  const location = useLocation()

  if (!ready) {
    return (
      <p className="px-4 py-16 text-center text-sm text-muted">Checking session…</p>
    )
  }

  if (!user) {
    return <Navigate to={expired ? '/login?expired=1' : '/login'} state={{ from: location.pathname }} replace />
  }

  if (roles && !roles.includes(user.role)) {
    const [to, label] = HOME[user.role] ?? ['/', 'Go to Home']
    const forWhom = roles.map((r) => `${r.toLowerCase()}s`).join(' and ')
    return (
      <div className="mx-auto max-w-xl px-4 py-24 text-center sm:px-6">
        <h1 className="font-display text-3xl font-semibold tracking-tight text-ink">This page isn't available to you</h1>
        <p className="mt-3 text-ink-soft">
          It is only for {forWhom}. You are logged in as{' '}
          <span className="font-medium text-ink">{user.username}</span> ({user.role.toLowerCase()}).
        </p>
        <Link to={to} className="btn-primary mt-8 inline-flex">
          {label}
        </Link>
      </div>
    )
  }

  return children
}
