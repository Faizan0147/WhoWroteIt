import { useMemo, useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Mail, Lock, User, Loader2, AlertCircle } from 'lucide-react'
import { useAuth } from '../context/authcontext'
import { homeForRole } from '../services/auth'

function roleMatches(userRole, wanted) {
  if (wanted === 'instructor') return userRole === 'Instructor' || userRole === 'Admin'
  return userRole === 'Student'
}

function Field({ icon: Icon, ...props }) {
  return (
    <div className="relative">
      <Icon className="absolute left-3.5 top-3.5 text-muted" size={18} />
      <input required className="input" {...props} />
    </div>
  )
}

export default function Auth({ mode = 'login' }) {
  const isLogin = mode === 'login'
  const { user, login, signup, logout } = useAuth()
  const [params, setParams] = useSearchParams()
  const role = params.get('role') === 'instructor' ? 'instructor' : 'student'

  const [form, setForm] = useState({ username: '', email: '', password: '', confirm: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const setRole = (next) => {
    const nextParams = new URLSearchParams(params)
    nextParams.set('role', next)
    setParams(nextParams, { replace: true })
    setError('')
  }

  const copy = useMemo(() => {
    if (role === 'instructor') {
      return {
        title: isLogin ? 'Instructor log in' : 'Instructors don’t sign up here',
        blurb: isLogin
          ? 'Use the account created for you by an admin.'
          : 'Instructor accounts are created by an admin. Switch to Log in, or choose Student to register.',
        side: 'Open your assignments, review queue, and decide on flagged submissions.',
      }
    }
    return {
      title: isLogin ? 'Student log in' : 'Create student account',
      blurb: isLogin
        ? 'Upload coursework and track processing status.'
        : 'Uses your @neduet.edu.pk email. New accounts are always Student.',
      side: 'Submit .py files, watch Processing → Complete, and let instructors review the analysis.',
    }
  }, [role, isLogin])

  // Same role already signed in → their dashboard
  if (user && roleMatches(user.role, role)) {
    return <Navigate to={homeForRole(user.role)} replace />
  }

  // Instructors cannot register — send them to login with instructor role selected
  if (!isLogin && role === 'instructor') {
    return <Navigate to="/login?role=instructor" replace />
  }

  // Different role already signed in → offer switch instead of dumping into Upload
  if (user && !roleMatches(user.role, role)) {
    return (
      <div className="mx-auto max-w-md px-4 py-16">
        <div className="panel p-8 text-center">
          <h1 className="font-display text-2xl font-semibold text-ink">Switch account</h1>
          <p className="mt-3 text-sm text-ink-soft">
            You are signed in as <strong className="text-ink">{user.username}</strong> ({user.role}).
            Log out to continue as {role === 'instructor' ? 'an instructor' : 'a student'}.
          </p>
          <div className="mt-6 flex flex-col gap-2">
            <Link to={homeForRole(user.role)} className="btn-ghost w-full justify-center">
              Stay as {user.role}
            </Link>
            <button
              type="button"
              className="btn-primary w-full"
              onClick={() => logout()}
            >
              Log out and continue
            </button>
          </div>
        </div>
      </div>
    )
  }

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (!isLogin && form.password !== form.confirm) {
      return setError('Passwords do not match.')
    }

    setLoading(true)
    try {
      if (isLogin) {
        await login({ username: form.username, password: form.password })
      } else {
        await signup({
          username: form.username,
          email: form.email,
          password: form.password,
        })
      }
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-0 px-4 pb-16 pt-10 lg:grid-cols-2 lg:gap-12 lg:px-6 lg:pt-16">
      <motion.div
        initial={{ opacity: 0, x: -16 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.5 }}
        className="hidden flex-col justify-center lg:flex"
      >
        <p className="font-display brand-mark text-4xl font-semibold text-ink">
          WhoWrote<span className="text-accent">It</span>
        </p>
        <p className="mt-4 max-w-sm text-lg leading-relaxed text-ink-soft">{copy.side}</p>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="panel mx-auto w-full max-w-md p-8"
      >
        <div className="grid grid-cols-2 gap-2 rounded-md border border-border bg-surface/80 p-1">
          <button
            type="button"
            onClick={() => setRole('student')}
            className={`rounded px-3 py-2.5 text-sm font-semibold transition ${
              role === 'student'
                ? 'bg-accent text-white'
                : 'text-ink-soft hover:bg-white hover:text-ink'
            }`}
          >
            Student
          </button>
          <button
            type="button"
            onClick={() => setRole('instructor')}
            className={`rounded px-3 py-2.5 text-sm font-semibold transition ${
              role === 'instructor'
                ? 'bg-accent text-white'
                : 'text-ink-soft hover:bg-white hover:text-ink'
            }`}
          >
            Instructor
          </button>
        </div>

        <h1 className="font-display mt-6 text-3xl font-semibold text-ink">{copy.title}</h1>
        <p className="mt-2 text-sm text-muted">{copy.blurb}</p>

        {role === 'instructor' && isLogin && (
          <p className="mt-3 rounded-md border border-border bg-accent-soft/50 px-3 py-2 text-xs text-ink-soft">
            Demo instructor: <code className="font-mono text-accent">instructor1</code> /{' '}
            <code className="font-mono text-accent">Instructor1!</code>
          </p>
        )}

        <div className="mt-5 flex gap-2 text-sm">
          <Link
            to={`/login?role=${role}`}
            className={`rounded-md px-3 py-1.5 font-medium ${
              isLogin ? 'bg-white text-accent shadow-sm' : 'text-muted hover:text-ink'
            }`}
          >
            Log in
          </Link>
          {role === 'student' ? (
            <Link
              to="/signup?role=student"
              className={`rounded-md px-3 py-1.5 font-medium ${
                !isLogin ? 'bg-white text-accent shadow-sm' : 'text-muted hover:text-ink'
              }`}
            >
              Sign up
            </Link>
          ) : (
            <span className="rounded-md px-3 py-1.5 text-muted" title="Instructors cannot self-register">
              Sign up unavailable
            </span>
          )}
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <Field
            icon={User}
            name="username"
            value={form.username}
            onChange={update}
            placeholder={role === 'instructor' ? 'Instructor username' : 'Student ID (username)'}
            autoComplete="username"
          />

          {!isLogin && (
            <Field
              icon={Mail}
              name="email"
              type="email"
              value={form.email}
              onChange={update}
              placeholder="you@neduet.edu.pk"
              autoComplete="email"
            />
          )}

          <Field
            icon={Lock}
            name="password"
            type="password"
            value={form.password}
            onChange={update}
            placeholder="Password"
            autoComplete={isLogin ? 'current-password' : 'new-password'}
          />

          {!isLogin && (
            <Field
              icon={Lock}
              name="confirm"
              type="password"
              value={form.confirm}
              onChange={update}
              placeholder="Confirm password"
              autoComplete="new-password"
            />
          )}

          {error && (
            <div className="flex items-center gap-2 rounded-md border border-ai/25 bg-[color-mix(in_srgb,var(--color-ai)_8%,white)] px-3 py-2.5 text-sm text-ai">
              <AlertCircle size={16} /> {error}
            </div>
          )}

          <button type="submit" className="btn-primary w-full" disabled={loading}>
            {loading ? (
              <>
                <Loader2 size={16} className="animate-spin" /> Please wait…
              </>
            ) : isLogin ? (
              role === 'instructor' ? 'Log in as instructor' : 'Log in as student'
            ) : (
              'Create student account'
            )}
          </button>
        </form>
      </motion.div>
    </div>
  )
}
