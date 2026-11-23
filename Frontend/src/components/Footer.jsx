import { Link } from 'react-router-dom'
import { useAuth } from '../context/authcontext'
import { homeForRole } from '../services/auth'

const MAIN_LINK = { Student: 'Upload', Instructor: 'Assignments', Admin: 'Users' }

export default function Footer() {
  const { user } = useAuth()
  return (
    <footer className="mt-auto border-t border-border/90 bg-[#dde3ea]/55">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-10 sm:flex-row sm:items-end sm:justify-between sm:px-6">
        <div>
          <p className="font-display brand-mark text-lg font-semibold text-ink">
            WhoWrote<span className="text-accent">It</span>
          </p>
          <p className="mt-1 max-w-sm text-sm text-muted">
            Function-level authorship signals and AST plagiarism checks — instructors decide.
          </p>
        </div>
        <div className="flex flex-wrap gap-5 text-sm text-ink-soft">
          <Link to="/about" className="hover:text-accent">
            How it works
          </Link>
          <Link to={user ? homeForRole(user.role) : '/login'} className="hover:text-accent">
            {user ? MAIN_LINK[user.role] : 'Log in'}
          </Link>
          <span className="text-muted">© {new Date().getFullYear()}</span>
        </div>
      </div>
    </footer>
  )
}
