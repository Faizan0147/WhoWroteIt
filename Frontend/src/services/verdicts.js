/** Display helpers — never invent a verdict when the value is null/missing. */

export function verdictClass(label) {
  if (label === 'AI_Generated') return 'verdict-ai'
  if (label === 'Needs_Review') return 'verdict-review'
  if (label === 'Human') return 'verdict-human'
  return 'bg-white text-ink-soft border border-border'
}

export function verdictLabel(label) {
  if (label === 'AI_Generated') return 'AI generated'
  if (label === 'Needs_Review') return 'Needs review'
  if (label === 'Human') return 'Human'
  return '—'
}

/** The API calls it Escalate; users see "Flag for investigation". */
export function actionLabel(type) {
  if (type === 'Accept') return 'Accepted'
  if (type === 'Override') return 'Overridden'
  if (type === 'Escalate') return 'Flagged for investigation'
  return type
}

export const INVESTIGATION_BADGE = 'Under investigation'

export function confidencePct(value) {
  if (value == null || Number.isNaN(Number(value))) return '—'
  return `${Math.round(Number(value) * 100)}%`
}

export function scoreOrDash(value) {
  if (value == null || Number.isNaN(Number(value))) return '—'
  return String(value)
}

export function formatWhen(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}
