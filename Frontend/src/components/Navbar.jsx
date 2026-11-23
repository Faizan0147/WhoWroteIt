import { useState } from 'react'
import { Link, NavLink, useNavigate, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Menu, X, LogOut } from 'lucide-react'
import { useAuth } from '../context/authcontext'
import { homeForRole } from '../services/auth'

function linksFor(role) {
  if (role === 'Admin') {
    return [
      { to: '/', label: 'Home' },
      { to: '/admin/users', label: 'Users' },
      { to: '/assignments', label: 'Assignments' },
      { to: '/analytics', label: 'Analytics' },
      { to: '/about', label: 'About' },
    ]
  }
  if (role === 'Instructor') {
    return [
      { to: '/', label: 'Home' },
      { to: '/assignments', label: 'Assignments' },
      { to: '/analytics', label: 'Analytics' },
      { to: '/about', label: 'About' },
    ]
  }
  if (role === 'Student') {
    return [
      { to: '/', label: 'Home' },
      { to: '/analyze', label: 'Upload' },
      { to: '/history', label: 'History' },
      { to: '/about', label: 'About' },
    ]
  }
  return [
    { to: '/', label: 'Home' },
    { to: '/about', label: 'About' },
  ]
}

export default function Navbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const onHero = pathname === '/'
  const links = linksFor(user?.role)

  const handleLogout = () => {
    logout()
    setOpen(false)
    navigate('/')
  }

  return (
    <header
      className={`sticky top-0 z-50 border-b backdrop-blur-md transition-colors ${
        onHero
          ? 'border-white/10 bg-[#12151c]/75'
          : 'border-border/80 bg-[#e8ecf1]/85'
      }`}
    >
      <nav className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
        <Link
          to={user ? homeForRole(user.role) : '/'}
          className="group flex items-baseline gap-2"
          onClick={() => setOpen(false)}
        >
          <span
            className={`font-display brand-mark text-xl font-semibold tracking-tight sm:text-2xl ${
              onHero ? 'text-[#f0f3f6]' : 'text-ink'
            }`}
          >
            WhoWrote<span className={onHero ? 'text-[#7ec8c4]' : 'text-accent'}>It</span>
          </span>
        </Link>

        <ul className="hidden items-center gap-1 md:flex">
          {links.map((l) => (
            <li key={l.to}>
              <NavLink
                to={l.to}
                className={({ isActive }) =>
                  `relative px-3 py-1.5 text-sm font-medium transition ${
                    isActive
                      ? onHero
                        ? 'text-[#7ec8c4]'
                        : 'text-accent'
                      : onHero
                        ? 'text-[#9aa8bc] hover:text-[#f0f3f6]'
                        : 'text-ink-soft hover:text-ink'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    {l.label}
                    {isActive && (
                      <motion.span
                        layoutId="nav-underline"
                        className={`absolute inset-x-2 -bottom-0.5 h-0.5 rounded-full ${
                          onHero ? 'bg-[#7ec8c4]' : 'bg-accent'
                        }`}
                      />
                    )}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>

        <div className="hidden items-center gap-3 md:flex">
          {user ? (
            <>
              <span className={`text-sm ${onHero ? 'text-[#9aa8bc]' : 'text-muted'}`}>
                <span className={`font-medium ${onHero ? 'text-[#f0f3f6]' : 'text-ink'}`}>
                  {user.username}
                </span>
                {user.role && (
                  <span className="ml-1.5 text-xs uppercase tracking-wide opacity-70">
                    · {user.role}
                  </span>
                )}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm transition ${
                  onHero
                    ? 'text-[#9aa8bc] hover:bg-white/10 hover:text-[#f0f3f6]'
                    : 'text-ink-soft hover:bg-white/70 hover:text-ink'
                }`}
              >
                <LogOut size={15} /> Logout
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login?role=student"
                className={`text-sm font-medium ${
                  onHero ? 'text-[#c5d0de] hover:text-white' : 'text-ink-soft hover:text-ink'
                }`}
              >
                Student
              </Link>
              <Link
                to="/login?role=instructor"
                className={
                  onHero
                    ? 'inline-flex items-center rounded-md bg-[#0c6b6b] px-3.5 py-1.5 text-sm font-semibold text-white hover:bg-[#084848]'
                    : 'btn-primary !px-3.5 !py-1.5 text-sm'
                }
              >
                Instructor
              </Link>
            </>
          )}
        </div>

        <button
          type="button"
          className={`inline-flex rounded-md p-2 md:hidden ${onHero ? 'text-[#f0f3f6]' : 'text-ink'}`}
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </nav>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className={`overflow-hidden border-t md:hidden ${
              onHero ? 'border-white/10 bg-[#12151c]' : 'border-border bg-[#e8ecf1]'
            }`}
          >
            <div className="space-y-1 px-4 py-3">
              {links.map((l) => (
                <NavLink
                  key={l.to}
                  to={l.to}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `block rounded-md px-3 py-2.5 text-sm font-medium ${
                      isActive
                        ? onHero
                          ? 'bg-white/10 text-[#7ec8c4]'
                          : 'bg-accent-soft text-accent'
                        : onHero
                          ? 'text-[#9aa8bc]'
                          : 'text-ink-soft'
                    }`
                  }
                >
                  {l.label}
                </NavLink>
              ))}
              <div className={`border-t pt-3 ${onHero ? 'border-white/10' : 'border-border'}`}>
                {user ? (
                  <button
                    type="button"
                    onClick={handleLogout}
                    className={`flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-sm ${
                      onHero ? 'text-[#9aa8bc]' : 'text-ink-soft'
                    }`}
                  >
                    <LogOut size={15} /> Logout ({user.username})
                  </button>
                ) : (
                  <div className="flex gap-2 px-1">
                    <Link
                      to="/login?role=student"
                      onClick={() => setOpen(false)}
                      className="btn-ghost flex-1 !py-2 text-sm"
                    >
                      Student
                    </Link>
                    <Link
                      to="/login?role=instructor"
                      onClick={() => setOpen(false)}
                      className="btn-primary flex-1 !py-2 text-sm"
                    >
                      Instructor
                    </Link>
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  )
}
