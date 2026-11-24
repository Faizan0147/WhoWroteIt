import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowLeft, Loader2, AlertCircle } from 'lucide-react'
import { getAssignment, queue, whenVisible } from '../../services/api'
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
  const [allUploads, setAllUploads] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const filtersOn = Boolean(verdict || status)

  useEffect(() => {
    getAssignment(assignmentId)
      .then(setAssignment)
      .catch((err) => setError(err.message || 'Not found'))
  }, [assignmentId])

  const fetchPage = useCallback(
    () =>
      queue(assignmentId, {
        verdict: verdict || undefined,
        status: status || undefined,
        all: allUploads || undefined,
        limit: 50,
        offset: 0,
      }),
    [assignmentId, verdict, status, allUploads]
  )

  useEffect(() => {
    setLoading(true)
    setError('')
    fetchPage()
      .then(setPage)
      .catch((err) => setError(err.message || 'Could not load queue.'))
      .finally(() => setLoading(false))
  }, [fetchPage])

  // While a file is still being analysed, refresh quietly every 5 s (only while this tab is visible)
  const analysing = page.items.some((row) => row.status === 'Pending')
  useEffect(() => {
    if (!analysing) return undefined
    const ctrl = new AbortController()
    const timer = setTimeout(async () => {
      await whenVisible(ctrl.signal)
      if (!ctrl.signal.aborted) fetchPage().then(setPage).catch(() => {})
    }, 5000)
    return () => {
      clearTimeout(timer)
      ctrl.abort()
    }
  }, [analysing, page, fetchPage])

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
        {allUploads ? 'Every upload' : "Each student's latest upload"}, most urgent first: flagged files, then
        possible plagiarism, then files that need your decision. {page.total} file{page.total === 1 ? '' : 's'}.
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
            <option value="AI_Generated">AI generated</option>
            <option value="Needs_Review">Needs review</option>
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
            <option value="Pending">Still analysing</option>
            <option value="Processed">Analysed, not reviewed</option>
            <option value="Needs_Review">System unsure</option>
            <option value="Reviewed">Reviewed by you</option>
          </select>
        </label>
        <label className="flex items-center gap-2 pb-2 text-sm text-ink-soft">
          <input type="checkbox" checked={allUploads} onChange={(e) => setAllUploads(e.target.checked)} />
          Show every upload, not just the latest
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
                        {row.flagged_function_count} flagged function{row.flagged_function_count === 1 ? '' : 's'} ·{' '}
                        {row.needs_review_function_count} unsure · {row.upload_count} upload
                        {row.upload_count === 1 ? '' : 's'}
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
                      <span className="text-xs tabular-nums text-muted" title="How sure the system is">
                        {pending ? '—' : `${confidencePct(row.aggregate_confidence)} sure`}
                      </span>
                      <span className="text-xs tabular-nums text-muted" title="Highest similarity to another student's file">
                        {pending ? '—' : `${scoreOrDash(row.plagiarism_score)}% similar`}
                      </span>
                      {row.status === 'Reviewed' ? (
                        <span className="rounded-md bg-human/10 px-2 py-1 text-xs font-medium text-human">Reviewed</span>
                      ) : (
                        !pending && (
                          <span className="rounded-md border border-border px-2 py-1 text-xs font-medium text-ink-soft">
                            To review
                          </span>
                        )
                      )}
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
