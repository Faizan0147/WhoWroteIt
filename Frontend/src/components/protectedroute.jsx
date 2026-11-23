import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/authcontext'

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
    if (user.role === 'Student') return <Navigate to="/analyze" replace />
    return <Navigate to="/assignments" replace />
  }

  return children
}
