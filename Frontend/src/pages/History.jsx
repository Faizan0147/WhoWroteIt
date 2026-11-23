import { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Clock, Trash2, Inbox, FileCode2 } from 'lucide-react'
import { getHistory, clearHistory } from '../services/history'

function verdictClass(label) {
  if (label === 'AI_Generated') return 'verdict-ai'
  if (label === 'Needs_Review') return 'verdict-review'
  if (label === 'Human') return 'verdict-human'
  return 'bg-white text-ink-soft'
}

function prettyVerdict(v) {
  if (v === 'AI_Generated') return 'AI generated'
  if (v === 'Needs_Review') return 'Needs review'
  if (v === 'Human') return 'Human'
  return v || '—'
}

export default function History() {
  const [items, setItems] = useState(getHistory())

  const handleClear = () => {
    clearHistory()
    setItems([])
  }

  const formatDate = (iso) =>
    new Date(iso).toLocaleString(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    })

  return (
    <div className="mx-auto max-w-4xl px-4 pb-20 pt-14 sm:px-6 sm:pt-16">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">History</p>
          <h1 className="font-display mt-2 text-4xl font-semibold tracking-tight text-ink">
            Recent scans
          </h1>
          <p className="mt-2 text-ink-soft">
            Saved in this browser
            {items.length > 0
              ? ` · ${items.length} ${items.length === 1 ? 'entry' : 'entries'}`
              : ''}
            .
          </p>
        </div>

        {items.length > 0 && (
          <button type="button" className="btn-ghost !py-2 text-sm" onClick={handleClear}>
            <Trash2 size={15} /> Clear all
          </button>
        )}
      </div>

      {items.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-12 flex flex-col items-center border border-dashed border-border px-6 py-16 text-center"
        >
          <Inbox size={36} className="text-muted" />
          <p className="mt-4 font-display text-xl font-semibold text-ink">No scans yet</p>
          <p className="mt-2 text-sm text-muted">Run an analysis to keep a local trail here.</p>
          <Link to="/analyze" className="btn-primary mt-6">
            Open analyzer
          </Link>
        </motion.div>
      ) : (
        <ul className="mt-10 space-y-3">
          <AnimatePresence>
            {items.map((item, i) => (
              <motion.li
                key={item.id}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.04 }}
                className="panel p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <FileCode2 className="mt-0.5 shrink-0 text-accent" size={20} />
                    <div>
                      <h3 className="font-display text-lg font-semibold text-ink">
                        {item.filename || 'Submission'}
                      </h3>
                      <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
                        <Clock size={12} /> {formatDate(item.date)}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-md px-2.5 py-1 text-xs font-semibold ${verdictClass(item.verdict)}`}
                    >
                      {prettyVerdict(item.verdict || item.author)}
                    </span>
                    {item.confidence != null && (
                      <span className="text-xs tabular-nums text-muted">
                        {Math.round(item.confidence * 100)}% conf.
                      </span>
                    )}
                  </div>
                </div>
                {item.text && (
                  <p className="mt-3 line-clamp-2 text-sm text-ink-soft">{item.text}</p>
                )}
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}
    </div>
  )
}
