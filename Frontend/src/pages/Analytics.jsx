import { useEffect, useState } from 'react'
import { AlertCircle, BarChart3, Loader2 } from 'lucide-react'
import { analyticsReport, listAssignments } from '../services/api'
import { useAuth } from '../context/authcontext'

const VERDICT_ROWS = [
  { key: 'AI_Generated', label: 'AI generated', bar: 'bg-ai' },
  { key: 'Needs_Review', label: 'System unsure', bar: 'bg-flag' },
  { key: 'Human', label: 'Human', bar: 'bg-human' },
  { key: 'Pending', label: 'Still analysing', bar: 'bg-muted' },
]

export default function Analytics() {
  const { user } = useAuth()
  const [assignments, setAssignments] = useState([])
  const [assignmentId, setAssignmentId] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const badRange = Boolean(from && to && from > to)

  useEffect(() => {
    listAssignments()
      .then(setAssignments)
      .catch(() => setAssignments([]))
  }, [])

  useEffect(() => {
    if (badRange) return undefined
    let cancelled = false
    setLoading(true)
    setError('')
    analyticsReport({ assignment_id: assignmentId, date_from: from, date_to: to })
      .then((r) => !cancelled && setReport(r))
      .catch((err) => !cancelled && setError(err.message || 'Could not load the report.'))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [assignmentId, from, to, badRange])

  const total = report?.total_submissions ?? 0
  const pct = (n) => (total ? Math.round((n / total) * 100) : 0)

  return (
    <div className="mx-auto max-w-5xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">{user?.role}</p>
      <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink">Analytics</h1>
      <p className="mt-2 text-ink-soft">
        {user?.role === 'Admin'
          ? 'Totals across every assignment, or pick one.'
          : 'Totals across your assignments, or pick one.'}{' '}
        Dates use the upload day.
      </p>

      <div className="mt-6 flex flex-wrap items-end gap-3">
        <label className="min-w-[14rem] flex-1 text-sm text-ink-soft">
          Assignment
          <select className="input input-plain mt-1" value={assignmentId} onChange={(e) => setAssignmentId(e.target.value)}>
            <option value="">All assignments</option>
            {assignments.map((a) => (
              <option key={a.assignment_id} value={a.assignment_id}>
                {a.title}
                {user?.role === 'Admin' ? ` · ${a.instructor_username}` : ''}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-ink-soft">
          From
          <input type="date" className="input input-plain mt-1" value={from} max={to || undefined}
            onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label className="text-sm text-ink-soft">
          To
          <input type="date" className="input input-plain mt-1" value={to} min={from || undefined}
            onChange={(e) => setTo(e.target.value)} />
        </label>
        {(assignmentId || from || to) && (
          <button type="button" className="btn-ghost !py-2.5 text-sm"
            onClick={() => { setAssignmentId(''); setFrom(''); setTo('') }}>
            Clear
          </button>
        )}
      </div>

      {badRange && (
        <p className="mt-4 flex items-start gap-2 text-sm text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /> The start date must be on or before the end date.
        </p>
      )}
      {error && (
        <p className="mt-6 flex items-start gap-2 rounded-md bg-ai/10 px-3 py-2.5 text-sm text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /> {error}
        </p>
      )}

      {loading && !report ? (
        <p className="mt-10 flex items-center gap-2 text-sm text-muted">
          <Loader2 className="animate-spin" size={16} /> Loading…
        </p>
      ) : report && !badRange && (
        report.is_empty ? (
          <div className="mt-10 flex flex-col items-center border border-dashed border-border px-6 py-16 text-center">
            <BarChart3 size={32} className="text-muted" />
            <p className="mt-3 font-display text-lg font-semibold text-ink">No uploads here yet</p>
            <p className="mt-1 text-sm text-muted">Try another assignment or a wider date range.</p>
          </div>
        ) : (
          <div className={loading ? 'opacity-60 transition-opacity' : 'transition-opacity'}>
            <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Stat label="Uploads" value={total} />
              <Stat label="Need a closer look" value={report.flagged_for_review}
                hint="AI generated or system unsure" tone="text-ai" />
              <Stat label="Possible plagiarism" value={report.plagiarism_flagged_count}
                hint="Similarity at or above the alert level" tone="text-flag" />
              <Stat label="Under investigation" value={report.escalated_count} />
            </div>

            <section className="panel mt-8 p-5">
              <h2 className="font-display text-lg font-semibold text-ink">Verdicts</h2>
              <ul className="mt-4 space-y-3">
                {VERDICT_ROWS.map(({ key, label, bar }) => {
                  const n = report.verdict_counts[key] ?? 0
                  return (
                    <li key={key}>
                      <div className="flex justify-between text-sm">
                        <span className="text-ink">{label}</span>
                        <span className="tabular-nums text-muted">{n} · {pct(n)}%</span>
                      </div>
                      <div className="mt-1 h-2 overflow-hidden rounded-full bg-border/60"
                        role="img" aria-label={`${label}: ${pct(n)}%`}>
                        <div className={`h-full rounded-full ${bar}`} style={{ width: `${pct(n)}%` }} />
                      </div>
                    </li>
                  )
                })}
              </ul>
              <p className="mt-4 text-sm text-ink-soft">
                Average highest similarity:{' '}
                <span className="font-medium text-ink">
                  {report.average_plagiarism_score == null ? '—' : `${Math.round(report.average_plagiarism_score)}%`}
                </span>
              </p>
            </section>
          </div>
        )
      )}
    </div>
  )
}

function Stat({ label, value, hint, tone = 'text-ink' }) {
  return (
    <div className="rounded-md border border-border bg-white px-4 py-3" title={hint}>
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className={`mt-1 font-display text-2xl font-semibold tabular-nums ${tone}`}>{value}</p>
      {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
    </div>
  )
}
