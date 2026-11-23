import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Mail, Lock, User, Loader2, AlertCircle } from 'lucide-react'
import { useAuth } from '../context/authcontext'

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
  const { user, login, signup } = useAuth()
  const location = useLocation()
  const redirectTo = location.state?.from || '/analyze'

  const [form, setForm] = useState({ username: '', email: '', password: '', confirm: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  if (user) return <Navigate to={redirectTo} replace />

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
        <p className="mt-4 max-w-sm text-lg leading-relaxed text-ink-soft">
          {isLogin
            ? 'Sign in to upload coursework or open the instructor review queue.'
            : 'Student registration uses your institutional email. Instructors are provisioned by an admin.'}
        </p>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="panel mx-auto w-full max-w-md p-8"
      >
        <h1 className="font-display text-3xl font-semibold text-ink">
          {isLogin ? 'Welcome back' : 'Create student account'}
        </h1>
        <p className="mt-2 text-sm text-muted">
          {isLogin
            ? 'Use your username and password.'
            : 'Accounts created here are always Student role.'}
        </p>

        <form onSubmit={handleSubmit} className="mt-8 space-y-4">
          <Field
            icon={User}
            name="username"
            value={form.username}
            onChange={update}
            placeholder={isLogin ? 'Username / student ID' : 'Student ID (username)'}
            autoComplete="username"
          />

          {!isLogin && (
            <Field
              icon={Mail}
              name="email"
              type="email"
              value={form.email}
              onChange={update}
              placeholder="Institutional email"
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
              'Log in'
            ) : (
              'Create account'
            )}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          {isLogin ? "Don't have an account? " : 'Already have an account? '}
          <Link
            to={isLogin ? '/signup' : '/login'}
            state={location.state}
            className="font-medium text-accent hover:underline"
          >
            {isLogin ? 'Sign up' : 'Log in'}
          </Link>
        </p>
      </motion.div>
    </div>
  )
}
