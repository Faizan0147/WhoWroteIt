import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Plus, Trash2, Loader2, AlertCircle, ClipboardList } from 'lucide-react'
import {
  listAssignments,
  createAssignment,
  deleteAssignment,
} from '../../services/api'
import { useAuth } from '../../context/authcontext'
import { formatWhen } from '../../services/verdicts'

export default function Assignments() {
  const { user } = useAuth()
  const canWrite = user?.role === 'Instructor'
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [dueLocal, setDueLocal] = useState('')

  const load = () => {
    setLoading(true)
    listAssignments()
      .then(setItems)
      .catch((err) => setError(err.message || 'Could not load assignments.'))
      .finally(() => setLoading(false))
  }

  useEffect(load, [])

  const onCreate = async (e) => {
    e.preventDefault()
    setFormError('')
    setSaving(true)
    try {
      const body = { title: title.trim(), description: description.trim() || null }
      if (dueLocal) body.due_date = new Date(dueLocal).toISOString()
      await createAssignment(body)
      setTitle('')
      setDescription('')
      setDueLocal('')
      load()
    } catch (err) {
      setFormError(err.message || 'Could not create assignment.')
    } finally {
      setSaving(false)
    }
  }

  const onDelete = async (id, title) => {
    setError('')
    if (!window.confirm(`Delete "${title}"? This cannot be undone.`)) return
    try {
      await deleteAssignment(id)
      load()
    } catch (err) {
      setError(err.message || 'Could not delete assignment.')
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">Instructor</p>
      <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink">
        Assignments
      </h1>
      <p className="mt-2 text-ink-soft">
        {canWrite
          ? 'Create labs, then open the review queue for each one.'
          : 'Read-only view of all assignments.'}
      </p>

      {canWrite && (
        <form onSubmit={onCreate} className="panel mt-8 space-y-3 p-5">
          <h2 className="font-display text-lg font-semibold text-ink">New assignment</h2>
          <input
            className="input"
            placeholder="Title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
            maxLength={150}
          />
          <textarea
            className="input min-h-[88px]"
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <label className="block text-sm text-ink-soft">
            Due date (optional)
            <input
              type="datetime-local"
              className="input mt-1"
              value={dueLocal}
              onChange={(e) => setDueLocal(e.target.value)}
            />
          </label>
          {formError && (
            <p className="flex items-start gap-2 text-sm text-ai">
              <AlertCircle size={16} className="mt-0.5 shrink-0" />
              {formError}
            </p>
          )}
          <button type="submit" className="btn-primary" disabled={saving || !title.trim()}>
            {saving ? <Loader2 className="animate-spin" size={16} /> : <Plus size={16} />}
            Create
          </button>
        </form>
      )}

      {error && (
        <p className="mt-6 flex items-start gap-2 rounded-md bg-ai/10 px-3 py-2.5 text-sm text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" />
          {error}
        </p>
      )}

      {loading ? (
        <p className="mt-10 flex items-center gap-2 text-sm text-muted">
          <Loader2 className="animate-spin" size={16} /> Loading…
        </p>
      ) : (
        <ul className="mt-8 space-y-3">
          {items.map((a, i) => (
            <motion.li
              key={a.assignment_id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.03 }}
              className="panel flex flex-wrap items-start justify-between gap-4 p-5"
            >
              <div>
                <h3 className="font-display text-lg font-semibold text-ink">{a.title}</h3>
                {a.description && <p className="mt-1 text-sm text-ink-soft">{a.description}</p>}
                <p className="mt-2 text-xs text-muted">
                  Due {a.due_date ? formatWhen(a.due_date) : '—'}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Link to={`/assignments/${a.assignment_id}/queue`} className="btn-primary !py-2 text-sm">
                  <ClipboardList size={15} /> Review queue
                </Link>
                {canWrite && (
                  <button
                    type="button"
                    className="btn-ghost !py-2 text-sm"
                    onClick={() => onDelete(a.assignment_id, a.title)}
                    aria-label={`Delete ${a.title}`}
                    title="Delete assignment (only possible before anyone uploads)"
                  >
                    <Trash2 size={15} />
                  </button>
                )}
              </div>
            </motion.li>
          ))}
          {items.length === 0 && (
            <li className="border border-dashed border-border px-6 py-12 text-center text-sm text-muted">
              No assignments yet.
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
