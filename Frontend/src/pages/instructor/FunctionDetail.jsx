import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft, GitCompare, Loader2 } from 'lucide-react'
import { functionDetail } from '../../services/api'
import { confidencePct, formatWhen, verdictClass, verdictLabel } from '../../services/verdicts'

const pct = (v) => `${Math.round(v * 100)}%`
const num = (v) => (Number.isInteger(v) ? String(v) : v.toFixed(1))

// The 12 features the model uses (SR-12), in plain words
const FEATURES = [
  ['identifier_avg_length', 'Average name length', 'Characters per variable or function name', (v) => `${num(v)} chars`],
  ['naming_convention_ratio', 'Consistent naming', 'Share of names that follow one naming style', pct],
  ['comment_density', 'Comment lines', 'Share of non-empty lines that are comments', pct],
  ['docstring_present', 'Docstring', 'Whether the function starts with a docstring', (v) => (v ? 'Yes' : 'No')],
  ['avg_line_length', 'Average line length', 'Characters per non-empty line', (v) => `${num(v)} chars`],
  ['empty_line_ratio', 'Blank lines', 'Share of lines that are empty', pct],
  ['ast_depth_avg', 'Average structure depth', 'How deeply the code is nested on average', num],
  ['ast_depth_max', 'Deepest structure', 'Deepest point of the syntax tree', num],
  ['branching_factor', 'Branching', 'Average number of child statements per node', num],
  ['nesting_depth_max', 'Deepest nesting', 'Most levels of if/for/while inside each other', num],
  ['decision_points', 'Decision points', 'Number of if, for, while, and similar branches', num],
  ['params_per_function', 'Parameters', 'Number of parameters the function takes', num],
]

export default function FunctionDetail() {
  const { functionId } = useParams()
  const [fn, setFn] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    functionDetail(functionId)
      .then((d) => !cancelled && setFn(d))
      .catch((err) => !cancelled && setError(err.message || 'Could not load this function.'))
    return () => {
      cancelled = true
    }
  }, [functionId])

  if (error) {
    return (
      <div className="mx-auto max-w-3xl px-4 pt-16">
        <Link to="/assignments" className="text-sm text-ink-soft hover:text-ink">← Assignments</Link>
        <p className="mt-6 flex items-start gap-2 text-ai">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /> {error}
        </p>
      </div>
    )
  }
  if (!fn) {
    return (
      <p className="mx-auto flex max-w-5xl items-center gap-2 px-4 pt-16 text-sm text-muted">
        <Loader2 className="animate-spin" size={16} /> Loading…
      </p>
    )
  }

  const v = fn.verdict
  const shown = v ? (v.needs_review ? 'Needs_Review' : v.predicted_label) : null

  return (
    <div className="mx-auto max-w-5xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <Link to={`/submissions/${fn.submission_id}`}
        className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-ink">
        <ArrowLeft size={14} /> Back to the file
      </Link>

      <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="break-all font-mono text-3xl font-semibold text-ink">{fn.function_name}</h1>
          <p className="mt-1 text-sm text-ink-soft">Lines {fn.start_line}–{fn.end_line}</p>
        </div>
        <span className={`rounded-md px-3 py-1.5 text-sm font-semibold ${verdictClass(shown)}`}>
          {v ? verdictLabel(shown) : 'Not classified'}
        </span>
      </div>

      {v && (
        <p className="mt-3 text-sm text-ink-soft">
          The model leans <strong className="text-ink">{verdictLabel(v.predicted_label)}</strong> with{' '}
          <strong className="text-ink">{confidencePct(v.confidence_score)}</strong> confidence
          {v.needs_review ? ', which is below the threshold, so it is marked unsure' : ''}. Model{' '}
          <code className="font-mono text-xs">{v.model_version}</code>, {formatWhen(v.classified_at)}.
        </p>
      )}

      <section className="mt-8">
        <h2 className="font-display text-xl font-semibold text-ink">Code</h2>
        <pre className="mt-3 overflow-x-auto rounded-lg border border-border bg-[#12151c] px-4 py-3 font-mono text-xs leading-5 text-[#c8d3e0]">
          {fn.source_snippet}
        </pre>
      </section>

      <section className="mt-10">
        <h2 className="font-display text-xl font-semibold text-ink">What the model looked at</h2>
        <p className="mt-1 text-sm text-ink-soft">Style and structure measurements of this function.</p>
        {fn.features ? (
          <dl className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([key, label, help, fmt]) => (
              <div key={key} className="rounded-md border border-border bg-white px-4 py-3">
                <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
                <dd className="mt-1 font-display text-xl font-semibold tabular-nums text-ink">{fmt(fn.features[key])}</dd>
                <dd className="mt-0.5 text-xs text-muted">{help}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="mt-3 text-sm text-muted">No measurements were stored for this function.</p>
        )}
      </section>

      <section className="mt-10">
        <h2 className="flex items-center gap-2 font-display text-xl font-semibold text-ink">
          <GitCompare size={18} className="text-accent" /> Similar functions in other files
        </h2>
        {fn.matches.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No similar functions were found in other students' files.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {fn.matches.map((m) => (
              <li key={m.other_function_id}>
                <Link to={`/functions/${m.other_function_id}`}
                  className="panel flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm hover:border-accent/40">
                  <code className="break-all font-mono text-accent">{m.other_function_name}</code>
                  <span className="font-semibold tabular-nums text-flag">{Math.round(m.function_similarity)}% similar</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
