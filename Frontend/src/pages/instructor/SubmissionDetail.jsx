import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Loader2, AlertCircle, GitCompare, ChevronRight } from 'lucide-react'
import {
  submissionDetail,
  reviewActions,
  acceptVerdict,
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
  actionLabel,
  INVESTIGATION_BADGE,
} from '../../services/verdicts'

// Long files: list the first functions and fold the source, so the page stays quick to use
const FIRST_FUNCTIONS = 20
const LONG_SOURCE_LINES = 150
const REMARK_MAX = 2000 // same limit as the API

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
  const [showAll, setShowAll] = useState(false)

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

  const runAction = async (call, failMessage) => {
    setActionError('')
    setBusy(true)
    try {
      await call()
      setRemark('')
      await load()
    } catch (err) {
      setActionError(err.message || failMessage)
    } finally {
      setBusy(false)
    }
  }

  const onAccept = () =>
    runAction(() => acceptVerdict(submissionId, remark.trim()), 'Accept failed.')
  const onOverride = () =>
    runAction(() => overrideVerdict(submissionId, newVerdict, remark.trim()), 'Override failed.')
  const onFlag = () =>
    runAction(() => escalateSubmission(submissionId, remark.trim()), 'Flag for investigation failed.')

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

  // Every review record keeps the system's original verdict; before any review it is still on the submission
  const systemVerdict = actions[0]?.original_verdict ?? detail.aggregate_verdict
  const canAccept = systemVerdict === 'Human' || systemVerdict === 'AI_Generated'
  const alreadyAccepted = actions.at(-1)?.action_type === 'Accept'
  const locked = detail.is_processing || busy
  const hasRemark = Boolean(remark.trim())
  const shownFunctions = showAll ? detail.functions : detail.functions.slice(0, FIRST_FUNCTIONS)
  const sourceLines = detail.source_code.split('\n').length

  return (
    <div className="mx-auto max-w-6xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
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
            {detail.is_escalated ? ` · ${INVESTIGATION_BADGE}` : ''}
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
        <Stat label="System confidence" value={detail.is_processing ? '—' : confidencePct(detail.aggregate_confidence)} />
        <Stat label="Functions analysed" value={String(detail.functions?.length ?? 0)} />
        <Stat
          label="Highest similarity"
          value={
            detail.is_processing || detail.plagiarism_score == null ? '—' : `${scoreOrDash(detail.plagiarism_score)}%`
          }
        />
      </div>

      {detail.scoring_note && (
        <p className="mt-6 rounded-md border border-flag/30 bg-flag/10 px-4 py-3 text-sm text-flag">
          {detail.scoring_note}
        </p>
      )}

      {/* Evidence on the left; the decision stays in view on the right (on phones it comes first) */}
      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_21rem] lg:items-start">
        <aside className="space-y-8 lg:sticky lg:top-20 lg:order-last lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto">
      {canReview && (
        <section className="panel space-y-3 p-5">
          <h2 className="font-display text-xl font-semibold text-ink">Review</h2>
          <p className="text-sm text-ink-soft">
            {detail.is_processing
              ? 'Available once the analysis has finished.'
              : 'Accept the system verdict if you agree. Override or flag for investigation need a remark.'}
          </p>
          <textarea
            className="input min-h-[80px]"
            placeholder="Remark (optional when accepting)"
            aria-label="Remark"
            aria-describedby="remark-count"
            maxLength={REMARK_MAX}
            value={remark}
            onChange={(e) => setRemark(e.target.value)}
            disabled={locked}
          />
          <p id="remark-count" className={`-mt-2 text-right text-xs tabular-nums ${remark.length >= REMARK_MAX ? 'text-ai' : 'text-muted'}`}>
            {remark.length} / {REMARK_MAX}
          </p>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="btn-primary !py-2 text-sm"
              disabled={locked || !canAccept || alreadyAccepted}
              onClick={onAccept}
            >
              {alreadyAccepted
                ? `Verdict accepted: ${verdictLabel(systemVerdict)}`
                : `Accept verdict${canAccept ? `: ${verdictLabel(systemVerdict)}` : ''}`}
            </button>
            {!detail.is_processing && !canAccept && (
              <span className="text-xs text-muted">
                The system could not decide this one. Override it with a verdict instead.
              </span>
            )}
            {alreadyAccepted && (
              <span className="text-xs text-muted">
                You accepted this. Override or flag it below if you change your mind.
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
            <select
              className="rounded-md border border-border bg-white px-3 py-2 text-sm"
              value={newVerdict}
              onChange={(e) => setNewVerdict(e.target.value)}
              disabled={locked}
              aria-label="New verdict"
            >
              <option value="Human">Human</option>
              <option value="AI_Generated">AI generated</option>
            </select>
            <button
              type="button"
              className="btn-ghost !py-2 text-sm"
              disabled={locked || !hasRemark}
              onClick={onOverride}
            >
              Override
            </button>
            <button
              type="button"
              className="btn-ghost !py-2 text-sm"
              disabled={locked || !hasRemark}
              onClick={onFlag}
              title="Refer this submission for further investigation, e.g. to an academic integrity committee. The verdict stays as it is."
            >
              Flag for investigation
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

      <section>
        <h2 className="font-display text-xl font-semibold text-ink">Audit trail</h2>
        {actions.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No review actions yet.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {actions.map((a) => (
              <li key={a.action_id} className="rounded-md border border-border bg-white px-4 py-3 text-sm">
                <span className="font-medium text-ink">{actionLabel(a.action_type)}</span>
                {a.new_verdict && (
                  <span className="text-ink-soft">
                    {' '}
                    → {verdictLabel(a.new_verdict)}
                  </span>
                )}
                <span className="mt-1 block text-xs text-muted">{formatWhen(a.created_at)}</span>
                {a.remark && <span className="mt-1 block text-ink-soft">{a.remark}</span>}
              </li>
            ))}
          </ul>
        )}
      </section>
        </aside>
        <div className="min-w-0">
      <section>
        <h2 className="font-display text-xl font-semibold text-ink">
          Per function{' '}
          <span className="font-sans text-sm font-normal text-muted">({detail.functions.length})</span>
        </h2>
        <ul className="mt-3 space-y-3">
          {shownFunctions.map((fn) => {
            const v = fn.verdict
            const display =
              v?.needs_review && !v?.flagged
                ? 'Needs_Review'
                : v?.predicted_label ?? null
            return (
              <li key={fn.function_id}>
                <Link
                  to={`/functions/${fn.function_id}`}
                  className="panel flex flex-wrap items-center justify-between gap-3 px-4 py-3 transition hover:border-accent/40"
                >
                  <div className="min-w-0">
                    <code className="break-all font-mono text-sm font-semibold text-ink">{fn.function_name}</code>
                    <span className="ml-2 text-xs text-muted">
                      lines {fn.start_line}–{fn.end_line}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {v?.flagged && <span className="text-xs font-medium text-ai">Flagged</span>}
                    <span className={`rounded px-2 py-0.5 text-xs font-semibold ${verdictClass(display)}`}>
                      {verdictLabel(display)}
                    </span>
                    <span className="text-xs tabular-nums text-muted">
                      {v ? confidencePct(v.confidence_score) : '—'}
                    </span>
                    <ChevronRight size={16} className="text-muted" aria-hidden="true" />
                  </div>
                </Link>
              </li>
            )
          })}
          {detail.functions.length === 0 && (
            <li className="text-sm text-muted">No functions extracted.</li>
          )}
        </ul>
        {detail.functions.length > FIRST_FUNCTIONS && (
          <button type="button" className="btn-ghost mt-3 !py-2 text-sm" onClick={() => setShowAll(!showAll)}>
            {showAll ? 'Show fewer' : `Show all ${detail.functions.length} functions`}
          </button>
        )}
      </section>

      {detail.similar_submissions?.length > 0 && (
        <section className="panel mt-10 p-5">
          <h2 className="font-display flex items-center gap-2 text-xl font-semibold text-ink">
            <GitCompare size={18} className="text-accent" /> Similar submissions
          </h2>
          <ul className="mt-3 space-y-2">
            {detail.similar_submissions.map((s) => (
              <li key={s.other_submission_id}>
                <Link
                  to={`/submissions/${s.other_submission_id}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-accent-soft/40"
                >
                  <span className="text-ink-soft">
                    Student <strong className="text-ink">{s.other_student_username}</strong>
                    {s.is_flagged ? ' · possible plagiarism' : ''}
                    {s.matched_functions?.length > 0 && (
                      <>
                        {' '}
                        · {s.matched_functions.length} matching function{s.matched_functions.length === 1 ? '' : 's'}
                      </>
                    )}
                  </span>
                  <span className="font-semibold tabular-nums text-flag">{Math.round(s.similarity_score)}% similar</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-10">
        <details open={sourceLines <= LONG_SOURCE_LINES}>
          <summary className="cursor-pointer font-display text-xl font-semibold text-ink">
            Source <span className="font-sans text-sm font-normal text-muted">({sourceLines} lines)</span>
          </summary>
          <pre className="mt-3 max-h-[70vh] overflow-auto rounded-lg border border-border bg-[#12151c] px-4 py-3 font-mono text-[11px] leading-5 text-[#9aa8bc]">
          {detail.source_code}
        </pre>
        </details>
      </section>

        </div>
      </div>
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
