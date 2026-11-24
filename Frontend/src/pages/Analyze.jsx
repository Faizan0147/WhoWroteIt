import { useEffect, useRef, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Upload, FileCode2, Loader2, AlertCircle, CheckCircle2, X } from 'lucide-react'
import { listAssignments, uploadFile, waitUntilComplete } from '../services/api'
import { useAuth } from '../context/authcontext'
import { formatWhen } from '../services/verdicts'

export default function Analyze() {
  const { user } = useAuth()
  const [assignments, setAssignments] = useState([])
  const [assignmentId, setAssignmentId] = useState('')
  const [file, setFile] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [accepted, setAccepted] = useState(null)
  const [status, setStatus] = useState(null)
  const inputRef = useRef(null)
  const abortRef = useRef(null)
  const [openedAt] = useState(() => Date.now())

  useEffect(() => {
    listAssignments()
      .then((list) => {
        setAssignments(list)
        // Pick for the student only when there is no choice to make
        if (list.length === 1) setAssignmentId(String(list[0].assignment_id))
      })
      .catch((err) => setError(err.message || 'Could not load assignments.'))
  }, [])

  useEffect(() => {
    return () => abortRef.current?.abort()
  }, [])

  if (user?.role === 'Instructor' || user?.role === 'Admin') {
    return <Navigate to="/assignments" replace />
  }

  const acceptFile = (f) => {
    setError('')
    setAccepted(null)
    setStatus(null)
    if (!f) return
    if (!f.name.toLowerCase().endsWith('.py')) {
      return setError('Only Python source files (.py) can be uploaded.')
    }
    if (f.size > 5 * 1024 * 1024) {
      return setError('The file is too large. The limit is 5 MB.')
    }
    if (f.size === 0) {
      return setError('The file is empty.')
    }
    setFile(f)
  }

  const onDrop = (e) => {
    e.preventDefault()
    setDragOver(false)
    acceptFile(e.dataTransfer.files?.[0])
  }

  const runUpload = async () => {
    if (!file) return setError('Choose a .py file first.')
    if (!assignmentId) return setError('Select an assignment.')

    setError('')
    setAccepted(null)
    setStatus(null)
    setLoading(true)
    abortRef.current?.abort()
    abortRef.current = new AbortController()

    let ack
    try {
      ack = await uploadFile(assignmentId, file)
    } catch (err) {
      setError(err.message || 'Upload failed. Please try again.')
      setLoading(false)
      return
    }
    // The upload is done; analysis carries on in the background while we poll
    setLoading(false)
    setAccepted(ack)
    setStatus({ state: ack.state, message: ack.message })
    setFile(null)
    if (inputRef.current) inputRef.current.value = ''
    try {
      await waitUntilComplete(ack.submission_id, {
        signal: abortRef.current.signal,
        onUpdate: setStatus,
      })
    } catch (err) {
      if (err.name !== 'AbortError') {
        setStatus({ state: 'Processing', message: 'Still processing. Check History in a minute.' })
      }
    }
  }

  const done = status?.state === 'Complete'
  const chosen = assignments.find((a) => String(a.assignment_id) === assignmentId)
  const isPastDue = (a) => a.due_date && Date.parse(a.due_date) < openedAt
  const sizeLabel = (bytes) => (bytes < 1024 ? `${bytes} bytes` : `${(bytes / 1024).toFixed(1)} KB`)

  return (
    <div className="mx-auto max-w-3xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
        <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">Upload</p>
        <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
          Submit coursework
        </h1>
        <p className="mt-3 max-w-xl text-ink-soft">
          Choose an assignment and upload a <code className="rounded bg-white/70 px-1.5 py-0.5 text-sm">.py</code>{' '}
          file. Your instructor reviews the analysis; you will see their decision in History.
        </p>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.08, duration: 0.45 }}
        className="panel mt-10 p-6 sm:p-7"
      >
        <label className="block text-sm font-medium text-ink">Assignment</label>
        <select
          value={assignmentId}
          onChange={(e) => setAssignmentId(e.target.value)}
          className="mt-2 w-full rounded-md border-[1.5px] border-border bg-white px-3 py-2.5 text-sm outline-none focus:border-accent"
        >
          {assignments.length === 0 && <option value="">No assignments are open yet</option>}
          {assignments.length > 1 && (
            <option value="" disabled>
              Choose an assignment…
            </option>
          )}
          {assignments.map((a) => (
            <option key={a.assignment_id} value={a.assignment_id}>
              {a.title} · {a.instructor_username}
              {a.due_date ? ` · due ${formatWhen(a.due_date)}` : ''}
              {isPastDue(a) ? ' (past due)' : ''}
            </option>
          ))}
        </select>
        {chosen?.description && <p className="mt-2 text-sm text-ink-soft">{chosen.description}</p>}
        {chosen && isPastDue(chosen) && (
          <p className="mt-2 text-xs text-flag">
            The due date has passed. You can still upload; your instructor will see the upload time.
          </p>
        )}

        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
          onClick={(e) => {
            if (e.target !== inputRef.current) inputRef.current?.click()
          }}
          // Keyboard users: Tab here, then Enter or Space opens the file picker
          role="button"
          tabIndex={0}
          aria-label="Choose a .py file to upload"
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              inputRef.current?.click()
            }
          }}
          className={`mt-5 flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-12 outline-none transition focus-visible:border-accent focus-visible:ring-4 focus-visible:ring-accent/20 ${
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
            tabIndex={-1}
            onChange={(e) => acceptFile(e.target.files?.[0])}
          />
          <Upload className={`mb-3 ${dragOver ? 'text-accent' : 'text-muted'}`} size={28} />
          <p className="text-sm font-medium text-ink">Drop a .py file here</p>
          <p className="mt-1 text-xs text-muted">or click (or press Enter) to browse · max 5 MB</p>
        </div>

        {file && (
          <div className="mt-4 flex items-center justify-between gap-3 rounded-md border border-border bg-white px-3 py-2.5">
            <div className="flex min-w-0 items-center gap-2">
              <FileCode2 className="shrink-0 text-accent" size={18} />
              <span className="truncate text-sm font-medium text-ink">{file.name}</span>
              <span className="shrink-0 text-xs text-muted">{sizeLabel(file.size)}</span>
            </div>
            <button
              type="button"
              aria-label="Remove file"
              onClick={(e) => {
                e.stopPropagation()
                setFile(null)
                setAccepted(null)
                setStatus(null)
              }}
              className="rounded p-1 text-muted hover:bg-paper hover:text-ink"
            >
              <X size={16} />
            </button>
          </div>
        )}

        <button
          type="button"
          className="btn-primary mt-6 w-full"
          disabled={loading || !file || !assignmentId}
          onClick={runUpload}
        >
          {loading ? (
            <>
              <Loader2 className="animate-spin" size={18} /> Uploading…
            </>
          ) : (
            <>
              <Upload size={18} /> {accepted ? 'Upload another file' : 'Upload file'}
            </>
          )}
        </button>
        {!file && !loading && assignmentId && (
          <p className="mt-2 text-center text-xs text-muted">Choose a .py file above to enable upload.</p>
        )}

        {error && (
          <p className="mt-4 flex items-start gap-2 rounded-md bg-ai/10 px-3 py-2.5 text-sm text-ai">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            {error}
          </p>
        )}

        {(accepted || status) && (
          <div className="mt-6 space-y-3 rounded-md border border-border bg-surface/80 px-4 py-4">
            {accepted && (
              <p className="flex items-start gap-2 text-sm text-ink-soft">
                <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-accent" />
                <span>
                  {accepted.message}
                  <span className="mt-1 block text-xs text-muted">
                    {accepted.filename} · {formatWhen(accepted.upload_timestamp)}
                  </span>
                </span>
              </p>
            )}
            {status && (
              <p className="flex items-start gap-2 text-sm text-ink">
                {done ? (
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-human" />
                ) : (
                  <Loader2 size={16} className="mt-0.5 shrink-0 animate-spin text-accent" />
                )}
                <span>
                  <span className="font-medium">{done ? 'Analysis complete' : 'Analysing your file…'}</span>
                  <span className="mt-0.5 block text-ink-soft">{status.message}</span>
                  {done && (
                    <Link to={`/history/${accepted.submission_id}`} className="mt-2 inline-block text-sm font-medium text-accent hover:underline">
                      View it in History →
                    </Link>
                  )}
                </span>
              </p>
            )}
          </div>
        )}
      </motion.div>
    </div>
  )
}
