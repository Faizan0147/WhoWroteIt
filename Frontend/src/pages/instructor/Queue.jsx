import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowLeft, Loader2, AlertCircle } from 'lucide-react'
import { getAssignment, queue } from '../../services/api'
import {
  verdictClass,
  verdictLabel,
  confidencePct,
  scoreOrDash,
  formatWhen,
} from '../../services/verdicts'

export default function Queue() {
  const { assignmentId } = useParams()
  const [assignment, setAssignment] = useState(null)
  const [page, setPage] = useState({ items: [], total: 0 })
  const [verdict, setVerdict] = useState('')
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const filtersOn = Boolean(verdict || status)

  useEffect(() => {
    getAssignment(assignmentId)
      .then(setAssignment)
      .catch((err) => setError(err.message || 'Not found'))
  }, [assignmentId])

  useEffect(() => {
    setLoading(true)
    setError('')
    queue(assignmentId, {
      verdict: verdict || undefined,
      status: status || undefined,
      limit: 50,
      offset: 0,
    })
      .then(setPage)
      .catch((err) => setError(err.message || 'Could not load queue.'))
      .finally(() => setLoading(false))
  }, [assignmentId, verdict, status])

  const clearFilters = () => {
    setVerdict('')
    setStatus('')
  }

  return (
    <div className="mx-auto max-w-5xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <Link to="/assignments" className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink">
        <ArrowLeft size={14} /> Assignments
      </Link>
      <h1 className="font-display mt-3 text-4xl font-semibold tracking-tight text-ink">
        {assignment?.title || 'Review queue'}
      </h1>
      <p className="mt-2 text-ink-soft">
        Sorted by risk from the API — {page.total} row{page.total === 1 ? '' : 's'}.
      </p>

      <div className="mt-6 flex flex-wrap items-end gap-3">
        <label className="text-sm text-ink-soft">
          Verdict
          <select
            className="mt-1 block min-w-[11rem] rounded-md border border-border bg-white px-3 py-2 text-sm text-ink"
            value={verdict}
            onChange={(e) => setVerdict(e.target.value)}
          >
            <option value="">All verdicts</option>
            <option value="Human">Human</option>
            <option value="AI_Generated">AI_Generated</option>
            <option value="Needs_Review">Needs_Review</option>
          </select>
        </label>
        <label className="text-sm text-ink-soft">
          Status
          <select
            className="mt-1 block min-w-[11rem] rounded-md border border-border bg-white px-3 py-2 text-sm text-ink"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="Pending">Pending</option>
            <option value="Processed">Processed</option>
            <option value="Needs_Review">Needs_Review</option>
            <option value="Reviewed">Reviewed</option>
          </select>
        </label>
        {filtersOn && (
          <button type="button" className="btn-ghost !py-2 text-sm" onClick={clearFilters}>
            Clear filters
          </button>
        )}
      </div>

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
          {page.items.map((row, i) => {
            const pending = row.status === 'Pending'
            return (
              <motion.li
                key={row.submission_id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.03 }}
              >
                <Link
                  to={`/submissions/${row.submission_id}`}
                  className="panel block p-5 transition hover:border-accent/40"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="font-display text-lg font-semibold text-ink">
                        {row.student_username}
                        <span className="ml-2 font-sans text-sm font-normal text-muted">
                          {row.filename}
                        </span>
                      </p>
                      <p className="mt-1 text-xs text-muted">{formatWhen(row.upload_timestamp)}</p>
                      <p className="mt-2 text-xs text-ink-soft">
                        Flagged {row.flagged_function_count} · Needs review{' '}
                        {row.needs_review_function_count} · Uploads {row.upload_count}
                        {row.is_escalated ? ' · Under investigation' : ''}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {pending ? (
                        <span className="rounded-md border border-border bg-white px-2.5 py-1 text-xs font-semibold text-ink-soft">
                          Processing
                        </span>
                      ) : (
                        <span
                          className={`rounded-md px-2.5 py-1 text-xs font-semibold ${verdictClass(row.aggregate_verdict)}`}
                        >
                          {verdictLabel(row.aggregate_verdict)}
                        </span>
                      )}
                      <span className="text-xs tabular-nums text-muted">
                        {pending ? '—' : confidencePct(row.aggregate_confidence)}
                      </span>
                      <span className="text-xs tabular-nums text-muted">
                        plag {pending ? '—' : scoreOrDash(row.plagiarism_score)}
                      </span>
                    </div>
                  </div>
                </Link>
              </motion.li>
            )
          })}
          {page.items.length === 0 && (
            <li className="border border-dashed border-border px-6 py-12 text-center text-sm text-muted">
              {filtersOn ? (
                <>
                  <p>No submissions match these filters.</p>
                  <p className="mt-2">
                    This lab may still have uploads — try{' '}
                    <button type="button" className="font-medium text-accent hover:underline" onClick={clearFilters}>
                      Clear filters
                    </button>{' '}
                    to see all rows.
                  </p>
                </>
              ) : (
                <p>No submissions for this assignment yet.</p>
              )}
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
