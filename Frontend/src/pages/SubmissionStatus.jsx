import { useEffect, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { ArrowLeft, Loader2, AlertCircle, CheckCircle2, Clock, FileCode2 } from 'lucide-react'
import { mySubmissions, submissionStatus, waitUntilComplete } from '../services/api'
import { useAuth } from '../context/authcontext'
import { formatWhen, verdictClass, verdictLabel } from '../services/verdicts'

export default function SubmissionStatus() {
  const { submissionId } = useParams()
  const { user } = useAuth()
  const [meta, setMeta] = useState(null)
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (user?.role !== 'Student') return undefined
    let cancelled = false
    const ctrl = new AbortController()

    ;(async () => {
      try {
        const list = await mySubmissions()
        const row = list.find((s) => String(s.submission_id) === String(submissionId))
        if (!row) {
          if (!cancelled) setError('We could not find this submission in your uploads.')
          return
        }
        if (!cancelled) setMeta(row)

        const first = await submissionStatus(submissionId, { signal: ctrl.signal })
        if (!cancelled) setStatus(first)

        if (first.state !== 'Complete') {
          await waitUntilComplete(submissionId, {
            signal: ctrl.signal,
            onUpdate: (s) => {
              if (!cancelled) setStatus(s)
            },
          })
        }
      } catch (err) {
        if (!cancelled && err.name !== 'AbortError') {
          setError(err.message || 'Could not load status.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()

    return () => {
      cancelled = true
      ctrl.abort()
    }
  }, [submissionId, user?.role])

  if (user?.role === 'Instructor' || user?.role === 'Admin') {
    return <Navigate to={`/submissions/${submissionId}`} replace />
  }

  const done = status?.state === 'Complete'
  const feedback = status?.instructor_feedback || meta?.instructor_feedback
  // An override to "Needs review" is not a decision yet, so students are not shown it as one
  const undecided = feedback?.action_type !== 'Escalate' && feedback?.verdict === 'Needs_Review'

  return (
    <div className="mx-auto max-w-3xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <Link
        to="/history"
        className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink"
      >
        <ArrowLeft size={14} /> History
      </Link>

      {loading && !meta && (
        <p className="mt-10 flex items-center gap-2 text-sm text-muted">
          <Loader2 className="animate-spin" size={16} /> Loading…
        </p>
      )}

      {error && (
        <p className="mt-8 flex items-start gap-2 rounded-md bg-ai/10 px-3 py-2.5 text-sm text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" />
          {error}
        </p>
      )}

      {meta && (
        <div className="panel mt-6 p-6">
          <div className="flex items-start gap-3">
            <FileCode2 className="mt-1 shrink-0 text-accent" size={22} />
            <div>
              <h1 className="font-display text-3xl font-semibold text-ink">{meta.filename}</h1>
              <p className="mt-1 text-sm text-ink-soft">{meta.assignment_title}</p>
              <p className="mt-2 flex items-center gap-1.5 text-xs text-muted">
                <Clock size={12} /> Uploaded {formatWhen(meta.upload_timestamp)}
              </p>
            </div>
          </div>

          <div className="mt-6 rounded-md border border-border bg-surface/80 px-4 py-4">
            {status ? (
              <p className="flex items-start gap-2 text-sm text-ink">
                {done ? (
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-human" />
                ) : (
                  <Loader2 size={16} className="mt-0.5 shrink-0 animate-spin text-accent" />
                )}
                <span>
                  <span className="font-medium">{done ? 'Analysis complete' : 'Analysing your file…'}</span>
                  <span className="mt-0.5 block text-ink-soft">{status.message}</span>
                </span>
              </p>
            ) : (
              <p className="flex items-center gap-2 text-sm text-muted">
                <Loader2 className="animate-spin" size={16} /> Checking status…
              </p>
            )}
          </div>

          {feedback && (
            <div className="mt-6 rounded-md border border-accent/30 bg-accent-soft/40 px-4 py-4">
              <p className="text-xs font-medium uppercase tracking-wide text-accent">
                Instructor review
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {feedback.action_type === 'Escalate' || undecided ? (
                  <span className="rounded-md border border-flag/40 bg-flag/10 px-2.5 py-1 text-xs font-semibold text-flag">
                    {undecided ? 'Still under review' : 'Under investigation'}
                  </span>
                ) : (
                  <span
                    className={`rounded-md px-2.5 py-1 text-xs font-semibold ${verdictClass(feedback.verdict)}`}
                  >
                    {verdictLabel(feedback.verdict)}
                  </span>
                )}
                <span className="text-xs text-muted">{formatWhen(feedback.reviewed_at)}</span>
              </div>
              <p className="mt-2 text-sm text-ink-soft">
                {feedback.action_type === 'Escalate'
                  ? 'Your instructor has referred this file for further review. You may be contacted about it.'
                  : undecided
                    ? 'Your instructor is still reviewing this file and has not made a final decision yet.'
                    : `Your instructor reviewed this file and decided: ${verdictLabel(feedback.verdict)}.`}
              </p>
              {feedback.remark && (
                <p className="mt-3 border-l-2 border-accent/40 pl-3 text-sm leading-relaxed text-ink">
                  “{feedback.remark}”
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
