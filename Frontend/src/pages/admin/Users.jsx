import { useEffect, useMemo, useState } from 'react'
import { AlertCircle, CheckCircle2, Loader2, UserPlus } from 'lucide-react'
import {
  adminChangeRole,
  adminCreateUser,
  adminDeactivateUser,
  adminListUsers,
  listAssignments,
} from '../../services/api'
import { useAuth } from '../../context/authcontext'
import { formatWhen } from '../../services/verdicts'

const ROLES = ['Student', 'Instructor', 'Admin']
const EMPTY = { username: '', email: '', password: '', role: 'Instructor' }

export default function Users() {
  const { user: me } = useAuth()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState(EMPTY)
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [showInactive, setShowInactive] = useState(true)
  const [assignments, setAssignments] = useState([])
  // An instructor who owns assignments must hand them to someone before a role change or deactivation
  const [handover, setHandover] = useState(null) // { user, action: 'role' | 'deactivate', role, to }

  const load = () =>
    Promise.all([adminListUsers(), listAssignments()])
      .then(([u, a]) => {
        setUsers(u)
        setAssignments(a)
      })
      .catch((err) => setError(err.message || 'Could not load users.'))
      .finally(() => setLoading(false))

  const ownedBy = (u) => assignments.filter((a) => a.instructor_id === u.user_id)
  const needsHandover = (u, role) => u.role === 'Instructor' && role !== 'Instructor' && ownedBy(u).length > 0

  useEffect(() => {
    load()
  }, [])

  const shown = useMemo(() => {
    const q = search.trim().toLowerCase()
    return users.filter(
      (u) =>
        (!q || u.username.toLowerCase().includes(q) || u.email.toLowerCase().includes(q)) &&
        (!roleFilter || u.role === roleFilter) &&
        (showInactive || u.is_active)
    )
  }, [users, search, roleFilter, showInactive])

  const counts = useMemo(
    () => Object.fromEntries(ROLES.map((r) => [r, users.filter((u) => u.role === r && u.is_active).length])),
    [users]
  )

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const onCreate = async (e) => {
    e.preventDefault()
    setFormError('')
    setNotice('')
    setSaving(true)
    try {
      const created = await adminCreateUser({ ...form, username: form.username.trim(), email: form.email.trim() })
      setForm(EMPTY)
      setNotice(`Created ${created.role.toLowerCase()} account "${created.username}". Share the password with them privately.`)
      await load()
    } catch (err) {
      setFormError(err.message || 'Could not create the account.')
    } finally {
      setSaving(false)
    }
  }

  const onRole = async (u, role) => {
    if (role === u.role) return
    if (needsHandover(u, role)) return setHandover({ user: u, action: 'role', role, to: '' })
    if (!window.confirm(`Change ${u.username} from ${u.role} to ${role}? They will get the new access right away.`)) {
      return
    }
    setError('')
    setNotice('')
    setBusyId(u.user_id)
    try {
      await adminChangeRole(u.user_id, role)
      setNotice(`${u.username} is now ${role === 'Admin' ? 'an' : 'a'} ${role}.`)
      await load()
    } catch (err) {
      setError(err.message || 'Could not change the role.')
    } finally {
      setBusyId(null)
    }
  }

  const onDeactivate = async (u) => {
    if (needsHandover(u, 'none')) return setHandover({ user: u, action: 'deactivate', to: '' })
    if (
      !window.confirm(
        `Deactivate ${u.username}? They will be logged out and cannot log in again. This cannot be undone from the app.`
      )
    ) {
      return
    }
    setError('')
    setNotice('')
    setBusyId(u.user_id)
    try {
      await adminDeactivateUser(u.user_id)
      setNotice(`${u.username} has been deactivated.`)
      await load()
    } catch (err) {
      setError(err.message || 'Could not deactivate the account.')
    } finally {
      setBusyId(null)
    }
  }

  const onHandover = async () => {
    const { user: u, action, role, to } = handover
    setError('')
    setNotice('')
    setBusyId(u.user_id)
    const taker = users.find((x) => String(x.user_id) === to)
    const n = ownedBy(u).length
    try {
      if (action === 'role') await adminChangeRole(u.user_id, role, Number(to))
      else await adminDeactivateUser(u.user_id, Number(to))
      setNotice(
        `${u.username} ${action === 'role' ? `is now ${role === 'Admin' ? 'an' : 'a'} ${role}` : 'has been deactivated'}. ` +
          `${n} assignment${n === 1 ? '' : 's'} moved to ${taker?.username}.`
      )
      setHandover(null)
      await load()
    } catch (err) {
      setError(err.message || 'Could not complete the change.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">Admin</p>
      <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink">Users</h1>
      <p className="mt-2 text-ink-soft">
        Create staff accounts, change roles and deactivate accounts. Students can also sign up themselves.
      </p>

      <div className="mt-6 grid grid-cols-3 gap-3">
        {ROLES.map((r) => (
          <div key={r} className="rounded-md border border-border bg-white px-4 py-3">
            <p className="text-xs uppercase tracking-wide text-muted">Active {r.toLowerCase()}s</p>
            <p className="mt-1 font-display text-2xl font-semibold tabular-nums text-ink">{counts[r] ?? 0}</p>
          </div>
        ))}
      </div>

      <form onSubmit={onCreate} className="panel mt-8 space-y-3 p-5">
        <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-ink">
          <UserPlus size={18} className="text-accent" /> New account
        </h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm text-ink-soft">
            Username
            <input className="input input-plain mt-1" name="username" value={form.username} onChange={update}
              required autoComplete="off" placeholder="e.g. dr.ahmed" />
          </label>
          <label className="block text-sm text-ink-soft">
            E-mail
            <input className="input input-plain mt-1" name="email" type="email" value={form.email} onChange={update}
              required autoComplete="off" placeholder="name@neduet.edu.pk" />
          </label>
          <label className="block text-sm text-ink-soft">
            Temporary password
            <input className="input input-plain mt-1" name="password" type="password" value={form.password}
              onChange={update} required minLength={8} autoComplete="new-password" placeholder="At least 8 characters" />
          </label>
          <label className="block text-sm text-ink-soft">
            Role
            <select className="input input-plain mt-1" name="role" value={form.role} onChange={update}>
              {ROLES.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </label>
        </div>
        {formError && (
          <p className="flex items-start gap-2 text-sm text-ai">
            <AlertCircle size={16} className="mt-0.5 shrink-0" /> {formError}
          </p>
        )}
        <button type="submit" className="btn-primary" disabled={saving}>
          {saving ? <Loader2 className="animate-spin" size={16} /> : <UserPlus size={16} />} Create account
        </button>
      </form>

      {notice && (
        <p className="mt-6 flex items-start gap-2 rounded-md bg-human/10 px-3 py-2.5 text-sm text-human">
          <CheckCircle2 size={16} className="mt-0.5 shrink-0" /> {notice}
        </p>
      )}
      {error && (
        <p className="mt-6 flex items-start gap-2 rounded-md bg-ai/10 px-3 py-2.5 text-sm text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /> {error}
        </p>
      )}

      <div className="mt-8 flex flex-wrap items-end gap-3">
        <label className="min-w-[14rem] flex-1 text-sm text-ink-soft">
          Search
          <input className="input input-plain mt-1" value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="Username or e-mail" />
        </label>
        <label className="text-sm text-ink-soft">
          Role
          <select className="mt-1 block min-w-[10rem] rounded-md border border-border bg-white px-3 py-2.5 text-sm text-ink"
            value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
            <option value="">All roles</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>{r}s</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 pb-2.5 text-sm text-ink-soft">
          <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
          Show deactivated
        </label>
      </div>

      {loading ? (
        <p className="mt-8 flex items-center gap-2 text-sm text-muted">
          <Loader2 className="animate-spin" size={16} /> Loading…
        </p>
      ) : (
        <ul className="mt-6 space-y-2">
          {shown.map((u) => {
            const self = u.user_id === me?.user_id
            const busy = busyId === u.user_id
            return (
              <li key={u.user_id}
                className={`panel flex flex-wrap items-center justify-between gap-3 px-5 py-4 ${u.is_active ? '' : 'opacity-60'}`}>
                {handover?.user.user_id === u.user_id && (
                  <HandoverPanel
                    handover={handover}
                    owned={ownedBy(u)}
                    candidates={users.filter((x) => x.role === 'Instructor' && x.is_active && x.user_id !== u.user_id)}
                    busy={busy}
                    onPick={(to) => setHandover({ ...handover, to })}
                    onConfirm={onHandover}
                    onCancel={() => setHandover(null)}
                  />
                )}
                <div className="min-w-0">
                  <p className="break-words font-display text-lg font-semibold text-ink">
                    {u.username}
                    {self && <span className="ml-2 font-sans text-xs font-normal text-muted">(you)</span>}
                  </p>
                  <p className="break-all text-sm text-ink-soft">{u.email}</p>
                  <p className="mt-1 text-xs text-muted">
                    Joined {formatWhen(u.created_at)}
                    {u.role === 'Instructor' && ` · ${ownedBy(u).length} assignment${ownedBy(u).length === 1 ? '' : 's'}`}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {u.is_active ? (
                    <>
                      <select
                        aria-label={`Role of ${u.username}`}
                        className="rounded-md border border-border bg-white px-3 py-2 text-sm text-ink"
                        value={u.role}
                        disabled={self || busy}
                        title={self ? 'You cannot change your own role' : undefined}
                        onChange={(e) => onRole(u, e.target.value)}
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>{r}</option>
                        ))}
                      </select>
                      <button type="button" className="btn-ghost !py-2 text-sm" disabled={self || busy}
                        title={self ? 'You cannot deactivate your own account' : undefined}
                        onClick={() => onDeactivate(u)}>
                        {busy ? <Loader2 className="animate-spin" size={14} /> : null} Deactivate
                      </button>
                    </>
                  ) : (
                    <span className="rounded-md border border-border px-2.5 py-1 text-xs font-medium text-muted">
                      {u.role} · Deactivated
                    </span>
                  )}
                </div>
              </li>
            )
          })}
          {shown.length === 0 && (
            <li className="border border-dashed border-border px-6 py-12 text-center text-sm text-muted">
              No accounts match.
            </li>
          )}
        </ul>
      )}
    </div>
  )
}

function HandoverPanel({ handover, owned, candidates, busy, onPick, onConfirm, onCancel }) {
  const { user, action, role, to } = handover
  const n = owned.length
  return (
    <div className="order-last w-full rounded-md border border-flag/30 bg-flag/10 p-4 text-sm">
      <p className="font-medium text-ink">
        {user.username} owns {n} assignment{n === 1 ? '' : 's'}
        {n <= 3 ? `: ${owned.map((a) => a.title).join(', ')}` : ''}. Who should take {n === 1 ? 'it' : 'them'} over?
      </p>
      <p className="mt-1 text-ink-soft">
        {action === 'role' ? `Then their role changes to ${role}.` : 'Then their account is deactivated.'} Uploads and
        reviews move with the assignments.
      </p>
      {candidates.length === 0 ? (
        <p className="mt-3 text-ai">There is no other active instructor. Create one first.</p>
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <select aria-label="New owner" className="rounded-md border border-border bg-white px-3 py-2 text-sm text-ink"
            value={to} onChange={(e) => onPick(e.target.value)} disabled={busy}>
            <option value="" disabled>Choose an instructor…</option>
            {candidates.map((c) => (
              <option key={c.user_id} value={c.user_id}>{c.username}</option>
            ))}
          </select>
          <button type="button" className="btn-primary !py-2 text-sm" disabled={!to || busy} onClick={onConfirm}>
            {busy && <Loader2 className="animate-spin" size={14} />}
            {action === 'role' ? `Move and make ${role}` : 'Move and deactivate'}
          </button>
          <button type="button" className="btn-ghost !py-2 text-sm" onClick={onCancel} disabled={busy}>Cancel</button>
        </div>
      )}
    </div>
  )
}
