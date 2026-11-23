import { useEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Upload,
  FileCode2,
  Loader2,
  AlertCircle,
  CheckCircle2,
  X,
  GitCompare,
  ScanSearch,
} from 'lucide-react'
import { analyzePythonFile, listAssignments } from '../services/api'
import { saveToHistory } from '../services/history'

const STAGES = [
  'Parsing source…',
  'Extracting functions…',
  'Scoring style features…',
  'Running classifier…',
  'Comparing AST fingerprints…',
]

function verdictClass(label) {
  if (label === 'AI_Generated') return 'verdict-ai'
  if (label === 'Needs_Review') return 'verdict-review'
  return 'verdict-human'
}

function verdictLabel(label) {
  if (label === 'AI_Generated') return 'AI generated'
  if (label === 'Needs_Review') return 'Needs review'
  return 'Human'
}

export default function Analyze() {
  const [assignments, setAssignments] = useState([])
  const [assignmentId, setAssignmentId] = useState('')
  const [file, setFile] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const [loading, setLoading] = useState(false)
  const [stageIdx, setStageIdx] = useState(0)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const inputRef = useRef(null)
  const stageTimer = useRef(null)

  useEffect(() => {
    listAssignments()
      .then((list) => {
        setAssignments(list)
        if (list[0]) setAssignmentId(list[0].assignment_id)
      })
      .catch(() => setAssignments([]))
  }, [])

  useEffect(() => {
    return () => {
      if (stageTimer.current) clearInterval(stageTimer.current)
    }
  }, [])

  const acceptFile = (f) => {
    setError('')
    setResult(null)
    if (!f) return
    if (!f.name.endsWith('.py')) {
      setError('Only Python (.py) files are accepted.')
      setFile(null)
      return
    }
    if (f.size > 5 * 1024 * 1024) {
      setError('File is larger than 5 MB.')
      setFile(null)
      return
    }
    setFile(f)
  }

  const onDrop = (e) => {
    e.preventDefault()
    setDragOver(false)
    acceptFile(e.dataTransfer.files?.[0])
  }

  const runAnalysis = async () => {
    if (!file) return setError('Choose a .py file first.')
    if (!assignmentId) return setError('Select an assignment.')

    setError('')
    setResult(null)
    setLoading(true)
    setStageIdx(0)

    stageTimer.current = setInterval(() => {
      setStageIdx((i) => (i < STAGES.length - 1 ? i + 1 : i))
    }, 420)

    try {
      const data = await analyzePythonFile({ file, assignmentId })
      setResult(data)
      saveToHistory({
        filename: data.filename,
        author: verdictLabel(data.aggregate_verdict),
        confidence: data.aggregate_confidence,
        text: `${data.functions?.length || 0} functions · plagiarism ${data.plagiarism_score ?? '—'}`,
        verdict: data.aggregate_verdict,
        plagiarism_score: data.plagiarism_score,
      })
    } catch (err) {
      setError(err.message || 'Analysis failed.')
    } finally {
      if (stageTimer.current) clearInterval(stageTimer.current)
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <motion.div
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45 }}
      >
        <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">Analyzer</p>
        <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
          Inspect a submission
        </h1>
        <p className="mt-3 max-w-xl text-ink-soft">
          Drop a student <code className="rounded bg-white/70 px-1.5 py-0.5 text-sm">.py</code> file.
          WhoWroteIt scores every function and checks structural similarity on the assignment.
        </p>
      </motion.div>

      <div className="mt-10 grid gap-8 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
        {/* Upload panel — interaction container */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.08, duration: 0.45 }}
          className="panel p-6 sm:p-7"
        >
          <label className="block text-sm font-medium text-ink">Assignment</label>
          <select
            value={assignmentId}
            onChange={(e) => setAssignmentId(e.target.value)}
            className="mt-2 w-full rounded-md border-[1.5px] border-border bg-white px-3 py-2.5 text-sm outline-none focus:border-accent"
          >
            {assignments.length === 0 && <option value="">No assignments loaded</option>}
            {assignments.map((a) => (
              <option key={a.assignment_id} value={a.assignment_id}>
                {a.title}
              </option>
            ))}
          </select>

          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
            onClick={() => inputRef.current?.click()}
            className={`mt-5 flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-12 transition ${
              dragOver
                ? 'border-accent bg-accent-soft'
                : 'border-border bg-surface/80 hover:border-accent/50 hover:bg-accent-soft/40'
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".py,text/x-python"
              className="hidden"
              onChange={(e) => acceptFile(e.target.files?.[0])}
            />
            <Upload className={`mb-3 ${dragOver ? 'text-accent' : 'text-muted'}`} size={28} />
            <p className="text-sm font-medium text-ink">Drop a .py file here</p>
            <p className="mt-1 text-xs text-muted">or click to browse · max 5 MB</p>
          </div>

          {file && (
            <div className="mt-4 flex items-center justify-between gap-3 rounded-md border border-border bg-white px-3 py-2.5">
              <div className="flex min-w-0 items-center gap-2">
                <FileCode2 className="shrink-0 text-accent" size={18} />
                <span className="truncate text-sm font-medium text-ink">{file.name}</span>
                <span className="shrink-0 text-xs text-muted">
                  {(file.size / 1024).toFixed(1)} KB
                </span>
              </div>
              <button
                type="button"
                aria-label="Remove file"
                onClick={(e) => {
                  e.stopPropagation()
                  setFile(null)
                  setResult(null)
                }}
                className="rounded p-1 text-muted hover:bg-paper hover:text-ink"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {error && (
            <div className="mt-4 flex items-start gap-2 rounded-md border border-ai/25 bg-[color-mix(in_srgb,var(--color-ai)_8%,white)] px-3 py-2.5 text-sm text-ai">
              <AlertCircle size={16} className="mt-0.5 shrink-0" />
              {error}
            </div>
          )}

          <button
            type="button"
            className="btn-primary mt-5 w-full"
            disabled={loading || !file}
            onClick={runAnalysis}
          >
            {loading ? (
              <>
                <Loader2 size={16} className="animate-spin" /> Analyzing…
              </>
            ) : (
              <>
                <ScanSearch size={16} /> Run analysis
              </>
            )}
          </button>

          <AnimatePresence>
            {loading && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="relative mt-5 overflow-hidden rounded-md border border-border bg-[#12151c] px-4 py-4"
              >
                <div className="scan-line pointer-events-none absolute inset-x-0 h-16 bg-gradient-to-b from-transparent via-[#0c6b6b]/40 to-transparent" />
                <p className="relative font-mono text-xs text-[#7ec8c4]">{STAGES[stageIdx]}</p>
                <div className="relative mt-3 h-1 overflow-hidden rounded-full bg-white/10">
                  <motion.div
                    className="h-full bg-[#0c6b6b]"
                    initial={{ width: '8%' }}
                    animate={{ width: `${((stageIdx + 1) / STAGES.length) * 100}%` }}
                    transition={{ duration: 0.35 }}
                  />
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>

        {/* Results */}
        <div className="min-h-[320px]">
          <AnimatePresence mode="wait">
            {!result && !loading && (
              <motion.div
                key="empty"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex h-full min-h-[320px] flex-col items-center justify-center rounded-lg border border-dashed border-border px-6 text-center"
              >
                <GitCompare className="text-muted" size={36} />
                <p className="mt-4 font-display text-xl font-semibold text-ink">Results appear here</p>
                <p className="mt-2 max-w-sm text-sm text-muted">
                  File verdict, per-function labels, confidence, and plagiarism hints once the scan finishes.
                </p>
              </motion.div>
            )}

            {result && (
              <motion.div
                key="result"
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.45 }}
                className="space-y-5"
              >
                <div className="panel p-6">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <p className="text-xs font-medium uppercase tracking-wide text-muted">
                        File verdict
                      </p>
                      <h2 className="font-display mt-1 text-2xl font-semibold text-ink">
                        {result.filename}
                      </h2>
                      <p className="mt-1 text-sm text-muted">{result.assignment_title}</p>
                    </div>
                    <span
                      className={`rounded-md px-3 py-1.5 text-sm font-semibold ${verdictClass(result.aggregate_verdict)}`}
                    >
                      {verdictLabel(result.aggregate_verdict)}
                    </span>
                  </div>

                  <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
                    <Stat
                      label="Confidence"
                      value={`${Math.round((result.aggregate_confidence || 0) * 100)}%`}
                    />
                    <Stat label="Functions" value={String(result.functions?.length ?? 0)} />
                    <Stat
                      label="Plagiarism"
                      value={
                        result.plagiarism_score != null ? String(result.plagiarism_score) : '—'
                      }
                    />
                  </div>
                </div>

                <div>
                  <h3 className="font-display text-lg font-semibold text-ink">Per function</h3>
                  <ul className="mt-3 space-y-3">
                    {result.functions?.map((fn, i) => (
                      <motion.li
                        key={fn.name}
                        initial={{ opacity: 0, x: 12 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: 0.08 + i * 0.06 }}
                        className="panel overflow-hidden"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                          <div className="flex items-center gap-2">
                            <code className="font-mono text-sm font-semibold text-ink">{fn.name}</code>
                            <span className="text-xs text-muted">{fn.line_count} lines</span>
                          </div>
                          <div className="flex items-center gap-2">
                            {fn.flagged && (
                              <span className="text-xs font-medium text-ai">Flagged</span>
                            )}
                            {fn.needs_review && !fn.flagged && (
                              <span className="text-xs font-medium text-flag">Review</span>
                            )}
                            <span
                              className={`rounded px-2 py-0.5 text-xs font-semibold ${verdictClass(fn.predicted_label === 'AI_Generated' && fn.needs_review ? 'Needs_Review' : fn.predicted_label)}`}
                            >
                              {verdictLabel(
                                fn.needs_review && !fn.flagged
                                  ? 'Needs_Review'
                                  : fn.predicted_label
                              )}
                            </span>
                            <span className="text-xs tabular-nums text-muted">
                              {Math.round(fn.confidence_score * 100)}%
                            </span>
                          </div>
                        </div>
                        {fn.snippet && (
                          <pre className="overflow-x-auto border-t border-border bg-[#12151c] px-4 py-3 font-mono text-[11px] leading-5 text-[#9aa8bc]">
                            {fn.snippet}
                          </pre>
                        )}
                      </motion.li>
                    ))}
                  </ul>
                </div>

                {result.similar_submissions?.length > 0 && (
                  <div className="panel p-5">
                    <h3 className="font-display flex items-center gap-2 text-lg font-semibold text-ink">
                      <GitCompare size={18} className="text-accent" /> Similar submissions
                    </h3>
                    <ul className="mt-3 space-y-2">
                      {result.similar_submissions.map((s) => (
                        <li
                          key={`${s.student}-${s.matched_function}`}
                          className="flex flex-wrap items-center justify-between gap-2 text-sm"
                        >
                          <span className="text-ink-soft">
                            Student <strong className="text-ink">{s.student}</strong> · matched{' '}
                            <code className="font-mono text-accent">{s.matched_function}</code>
                          </span>
                          <span className="font-semibold tabular-nums text-flag">{s.similarity}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <p className="flex items-start gap-2 text-sm text-muted">
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-accent" />
                  Advisory only — instructors review and decide. This demo uses a sample scan when the
                  live API is not connected.
                </p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}

function Stat({ label, value }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="font-display mt-1 text-2xl font-semibold tabular-nums text-ink">{value}</p>
    </div>
  )
}
