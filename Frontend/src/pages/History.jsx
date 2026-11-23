import { useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Clock, Inbox, FileCode2, Loader2, AlertCircle, ChevronRight } from 'lucide-react'
import { mySubmissions } from '../services/api'
import { useAuth } from '../context/authcontext'
import { formatWhen, verdictClass, verdictLabel } from '../services/verdicts'

export default function History() {
  const { user } = useAuth()
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user?.role !== 'Student') return
    mySubmissions()
      .then(setItems)
      .catch((err) => setError(err.message || 'Could not load submissions.'))
      .finally(() => setLoading(false))
  }, [user?.role])

  if (user?.role === 'Instructor' || user?.role === 'Admin') {
    return <Navigate to="/assignments" replace />
  }

  return (
    <div className="mx-auto max-w-4xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <div>
        <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">History</p>
        <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink">
          My submissions
        </h1>
        <p className="mt-2 text-ink-soft">
          Track processing here. Once your instructor has reviewed a file, open its row to read the review.
        </p>
      </div>

      {loading && (
        <p className="mt-12 flex items-center gap-2 text-sm text-muted">
          <Loader2 className="animate-spin" size={16} /> Loading…
        </p>
      )}

      {error && (
        <p className="mt-8 flex items-start gap-2 rounded-md bg-ai/10 px-3 py-2.5 text-sm text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" />
          {error}
        </p>
      )}

      {!loading && !error && items.length === 0 && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-12 flex flex-col items-center border border-dashed border-border px-6 py-16 text-center"
        >
          <Inbox size={36} className="text-muted" />
          <p className="mt-4 font-display text-xl font-semibold text-ink">No submissions yet</p>
          <p className="mt-2 text-sm text-muted">Upload a file to see it listed here.</p>
          <Link to="/analyze" className="btn-primary mt-6">
            Upload coursework
          </Link>
        </motion.div>
      )}

      {!loading && items.length > 0 && (
        <ul className="mt-10 space-y-3">
          {items.map((item, i) => (
            <motion.li
              key={item.submission_id}
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.04 }}
            >
              <Link
                to={`/history/${item.submission_id}`}
                className="panel flex flex-wrap items-start justify-between gap-3 p-5 transition hover:border-accent/40"
              >
                <div className="flex items-start gap-3">
                  <FileCode2 className="mt-0.5 shrink-0 text-accent" size={20} />
                  <div>
                    <h3 className="font-display text-lg font-semibold text-ink">{item.filename}</h3>
                    <p className="mt-1 text-sm text-ink-soft">{item.assignment_title}</p>
                    <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
                      <Clock size={12} /> {formatWhen(item.upload_timestamp)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {item.instructor_feedback ? (
                    item.instructor_feedback.action_type === 'Escalate' ||
                    item.instructor_feedback.verdict === 'Needs_Review' ? (
                      <span className="rounded-md border border-flag/40 bg-flag/10 px-2.5 py-1 text-xs font-semibold text-flag">
                        {item.instructor_feedback.action_type === 'Escalate' ? 'Under investigation' : 'Still under review'}
                      </span>
                    ) : (
                      <span
                        className={`rounded-md px-2.5 py-1 text-xs font-semibold ${verdictClass(item.instructor_feedback.verdict)}`}
                      >
                        Reviewed: {verdictLabel(item.instructor_feedback.verdict)}
                      </span>
                    )
                  ) : (
                    <span
                      className={`rounded-md px-2.5 py-1 text-xs font-semibold ${
                        item.state === 'Complete'
                          ? 'bg-accent-soft text-accent'
                          : 'bg-white text-ink-soft border border-border'
                      }`}
                    >
                      {item.state === 'Complete' ? 'Awaiting review' : 'Analysing…'}
                    </span>
                  )}
                  <ChevronRight size={18} className="text-muted" />
                </div>
              </Link>
            </motion.li>
          ))}
        </ul>
      )}
    </div>
  )
}
