import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Loader2, AlertCircle, GitCompare } from 'lucide-react'
import {
  submissionDetail,
  reviewActions,
  overrideVerdict,
  escalateSubmission,
  waitUntilComplete,
} from '../../services/api'
import { useAuth } from '../../context/authcontext'
import {
  verdictClass,
  verdictLabel,
  confidencePct,
  scoreOrDash,
  formatWhen,
} from '../../services/verdicts'

export default function SubmissionDetail() {
  const { submissionId } = useParams()
  const { user } = useAuth()
  const canReview = user?.role === 'Instructor'
  const [detail, setDetail] = useState(null)
  const [actions, setActions] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [remark, setRemark] = useState('')
  const [newVerdict, setNewVerdict] = useState('Human')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [d, a] = await Promise.all([
        submissionDetail(submissionId),
        reviewActions(submissionId),
      ])
      setDetail(d)
      setActions(a)
    } catch (err) {
      setError(err.message || 'Not found')
      setDetail(null)
    } finally {
      setLoading(false)
    }
  }, [submissionId])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    if (!detail?.is_processing) return undefined
    const ctrl = new AbortController()
    waitUntilComplete(submissionId, { signal: ctrl.signal }).then(() => {
      if (!ctrl.signal.aborted) load()
    })
    return () => ctrl.abort()
  }, [detail?.is_processing, submissionId, load])

  const onOverride = async (e) => {
    e.preventDefault()
    setActionError('')
    setBusy(true)
    try {
      await overrideVerdict(submissionId, newVerdict, remark.trim())
      setRemark('')
      await load()
    } catch (err) {
      setActionError(err.message || 'Override failed.')
    } finally {
      setBusy(false)
    }
  }

  const onEscalate = async () => {
    setActionError('')
    setBusy(true)
    try {
      await escalateSubmission(submissionId, remark.trim())
      setRemark('')
      await load()
    } catch (err) {
      setActionError(err.message || 'Escalate failed.')
    } finally {
      setBusy(false)
    }
  }

  if (loading) {
    return (
      <p className="mx-auto flex max-w-5xl items-center gap-2 px-4 pt-16 text-sm text-muted">
        <Loader2 className="animate-spin" size={16} /> Loading…
      </p>
    )
  }

  if (error || !detail) {
    return (
      <div className="mx-auto max-w-3xl px-4 pt-16">
        <Link to="/assignments" className="text-sm text-ink-soft hover:text-ink">
          ← Assignments
        </Link>
        <p className="mt-6 flex items-start gap-2 text-ai">
          <AlertCircle size={16} className="mt-0.5" />
          {error || 'Not found'}
        </p>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-5xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <Link
        to={`/assignments/${detail.assignment_id}/queue`}
        className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink"
      >
        <ArrowLeft size={14} /> Queue
      </Link>

      <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-semibold text-ink sm:text-4xl">
            {detail.filename}
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            {detail.student_username} · {formatWhen(detail.upload_timestamp)}
            {detail.is_escalated ? ' · Escalated' : ''}
          </p>
        </div>
        {detail.is_processing ? (
          <span className="rounded-md border border-border bg-white px-3 py-1.5 text-sm font-semibold text-ink-soft">
            Analysis in progress
          </span>
        ) : (
          <span
            className={`rounded-md px-3 py-1.5 text-sm font-semibold ${verdictClass(detail.aggregate_verdict)}`}
          >
            {verdictLabel(detail.aggregate_verdict)}
          </span>
        )}
      </div>

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
        <Stat label="Confidence" value={detail.is_processing ? '—' : confidencePct(detail.aggregate_confidence)} />
        <Stat label="Functions" value={String(detail.functions?.length ?? 0)} />
        <Stat
          label="Plagiarism"
          value={detail.is_processing ? '—' : scoreOrDash(detail.plagiarism_score)}
        />
      </div>

      {detail.scoring_note && (
        <p className="mt-6 rounded-md border border-flag/30 bg-flag/10 px-4 py-3 text-sm text-flag">
          {detail.scoring_note}
        </p>
      )}

      <section className="mt-10">
        <h2 className="font-display text-xl font-semibold text-ink">Per function</h2>
        <ul className="mt-3 space-y-3">
          {detail.functions.map((fn) => {
            const v = fn.verdict
            const display =
              v?.needs_review && !v?.flagged
                ? 'Needs_Review'
                : v?.predicted_label ?? null
            return (
              <li key={fn.function_id} className="panel overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <div>
                    <code className="font-mono text-sm font-semibold text-ink">{fn.function_name}</code>
                    <span className="ml-2 text-xs text-muted">
                      lines {fn.start_line}–{fn.end_line}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {v?.flagged && <span className="text-xs font-medium text-ai">Flagged</span>}
                    {v?.needs_review && !v?.flagged && (
                      <span className="text-xs font-medium text-flag">Needs review</span>
                    )}
                    <span className={`rounded px-2 py-0.5 text-xs font-semibold ${verdictClass(display)}`}>
                      {verdictLabel(display)}
                    </span>
                    <span className="text-xs tabular-nums text-muted">
                      {v ? confidencePct(v.confidence_score) : '—'}
                    </span>
                  </div>
                </div>
              </li>
            )
          })}
          {detail.functions.length === 0 && (
            <li className="text-sm text-muted">No functions extracted.</li>
          )}
        </ul>
      </section>

      {detail.similar_submissions?.length > 0 && (
        <section className="panel mt-10 p-5">
          <h2 className="font-display flex items-center gap-2 text-xl font-semibold text-ink">
            <GitCompare size={18} className="text-accent" /> Similar submissions
          </h2>
          <ul className="mt-3 space-y-2">
            {detail.similar_submissions.map((s) => (
              <li
                key={s.other_submission_id}
                className="flex flex-wrap items-center justify-between gap-2 text-sm"
              >
                <span className="text-ink-soft">
                  Student <strong className="text-ink">{s.other_student_username}</strong>
                  {s.is_flagged ? ' · flagged' : ''}
                  {s.matched_functions?.[0] && (
                    <>
                      {' '}
                      · matched{' '}
                      <code className="font-mono text-accent">
                        {s.matched_functions[0].other_function_name}
                      </code>
                    </>
                  )}
                </span>
                <span className="font-semibold tabular-nums text-flag">{s.similarity_score}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-10">
        <h2 className="font-display text-xl font-semibold text-ink">Source</h2>
        <pre className="mt-3 overflow-x-auto rounded-lg border border-border bg-[#12151c] px-4 py-3 font-mono text-[11px] leading-5 text-[#9aa8bc]">
          {detail.source_code}
        </pre>
      </section>

      {canReview && (
        <section className="panel mt-10 space-y-3 p-5">
          <h2 className="font-display text-xl font-semibold text-ink">Review actions</h2>
          <p className="text-sm text-ink-soft">
            Disabled while analysis is still running. Remark is required.
          </p>
          <textarea
            className="input min-h-[80px]"
            placeholder="Remark"
            value={remark}
            onChange={(e) => setRemark(e.target.value)}
            disabled={detail.is_processing || busy}
          />
          <div className="flex flex-wrap items-center gap-2">
            <select
              className="rounded-md border border-border bg-white px-3 py-2 text-sm"
              value={newVerdict}
              onChange={(e) => setNewVerdict(e.target.value)}
              disabled={detail.is_processing || busy}
            >
              <option value="Human">Human</option>
              <option value="AI_Generated">AI_Generated</option>
              <option value="Needs_Review">Needs_Review</option>
            </select>
            <button
              type="button"
              className="btn-primary !py-2 text-sm"
              disabled={detail.is_processing || busy || !remark.trim()}
              onClick={onOverride}
            >
              Override
            </button>
            <button
              type="button"
              className="btn-ghost !py-2 text-sm"
              disabled={detail.is_processing || busy || !remark.trim()}
              onClick={onEscalate}
            >
              Escalate
            </button>
          </div>
          {actionError && (
            <p className="flex items-start gap-2 text-sm text-ai">
              <AlertCircle size={16} className="mt-0.5 shrink-0" />
              {actionError}
            </p>
          )}
        </section>
      )}

      <section className="mt-10">
        <h2 className="font-display text-xl font-semibold text-ink">Audit trail</h2>
        {actions.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No review actions yet.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {actions.map((a) => (
              <li key={a.action_id} className="rounded-md border border-border bg-white px-4 py-3 text-sm">
                <span className="font-medium text-ink">{a.action_type}</span>
                {a.new_verdict && (
                  <span className="text-ink-soft">
                    {' '}
                    → {verdictLabel(a.new_verdict)}
                  </span>
                )}
                <span className="mt-1 block text-xs text-muted">{formatWhen(a.created_at)}</span>
                <span className="mt-1 block text-ink-soft">{a.remark}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function Stat({ label, value }) {
  return (
    <div className="rounded-md border border-border bg-white px-4 py-3">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 font-display text-2xl font-semibold tabular-nums text-ink">{value}</p>
    </div>
  )
}
