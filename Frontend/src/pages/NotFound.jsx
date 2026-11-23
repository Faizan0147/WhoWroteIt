import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useAuth } from '../context/authcontext'
import { homeForRole } from '../services/auth'

const MAIN_LINK = { Student: 'Upload coursework', Instructor: 'My assignments', Admin: 'Manage users' }

export default function NotFound() {
  const { user } = useAuth()
  return (
    <div className="mx-auto flex max-w-lg flex-col items-start px-4 py-24 sm:px-6">
      <motion.p
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="font-display text-7xl font-semibold text-accent"
      >
        404
      </motion.p>
      <motion.h1
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.08 }}
        className="font-display mt-4 text-2xl font-semibold text-ink"
      >
        We couldn’t find that page.
      </motion.h1>
      <motion.p
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.14 }}
        className="mt-2 text-ink-soft"
      >
        The link may be mistyped, or the page may have moved. Try one of these instead.
      </motion.p>
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="mt-8 flex flex-wrap gap-3"
      >
        <Link to="/" className="btn-primary">
          Go home
        </Link>
        <Link to={user ? homeForRole(user.role) : '/login'} className="btn-ghost">
          {user ? MAIN_LINK[user.role] : 'Log in'}
        </Link>
      </motion.div>
    </div>
  )
}
