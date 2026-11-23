import { motion } from 'framer-motion'

const LINES = [
  { indent: 0, tokens: [{ t: 'def ', c: 'kw' }, { t: 'merge_sort', c: 'fn' }, { t: '(arr):', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'if ', c: 'kw' }, { t: 'len(arr) <= 1:', c: 'plain' }] },
  { indent: 2, tokens: [{ t: 'return ', c: 'kw' }, { t: 'arr', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'mid = len(arr) // 2', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'left = ', c: 'plain' }, { t: 'merge_sort', c: 'fn' }, { t: '(arr[:mid])', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'right = ', c: 'plain' }, { t: 'merge_sort', c: 'fn' }, { t: '(arr[mid:])', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'return ', c: 'kw' }, { t: 'merge(left, right)', c: 'plain' }] },
  { indent: 0, tokens: [{ t: '', c: 'plain' }] },
  { indent: 0, tokens: [{ t: 'def ', c: 'kw' }, { t: 'partition', c: 'fn' }, { t: '(a, lo, hi):', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'pivot = a[hi]', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'i = lo', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'for ', c: 'kw' }, { t: 'j ', c: 'plain' }, { t: 'in ', c: 'kw' }, { t: 'range(lo, hi):', c: 'plain' }] },
  { indent: 2, tokens: [{ t: 'if ', c: 'kw' }, { t: 'a[j] <= pivot:', c: 'plain' }] },
  { indent: 3, tokens: [{ t: 'a[i], a[j] = a[j], a[i]', c: 'plain' }] },
  { indent: 3, tokens: [{ t: 'i += 1', c: 'plain' }] },
  { indent: 0, tokens: [{ t: '', c: 'plain' }] },
  { indent: 0, tokens: [{ t: '# style · nesting · identifier habits', c: 'cmt' }] },
  { indent: 0, tokens: [{ t: 'def ', c: 'kw' }, { t: 'quick_sort', c: 'fn' }, { t: '(a, lo=0, hi=None):', c: 'plain' }] },
  { indent: 1, tokens: [{ t: 'if ', c: 'kw' }, { t: 'hi is None:', c: 'plain' }] },
  { indent: 2, tokens: [{ t: 'hi = len(a) - 1', c: 'plain' }] },
]

const colorMap = {
  kw: 'text-[#5fd4cf]',
  fn: 'text-[#e8eef8]',
  cmt: 'text-[#6d7a90] italic',
  plain: 'text-[#b0bfd4]',
}

function Line({ line, i }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: 0.35 + i * 0.035, duration: 0.35 }}
      className="flex font-mono text-[12px] leading-6 sm:text-[13px] sm:leading-7"
    >
      <span className="mr-4 w-5 shrink-0 text-right text-[#5a6578] select-none">{i + 1}</span>
      <span style={{ paddingLeft: `${line.indent * 1.15}rem` }}>
        {line.tokens.map((tok, ti) => (
          <span key={ti} className={colorMap[tok.c]}>
            {tok.t}
          </span>
        ))}
      </span>
    </motion.div>
  )
}

export default function CodeHeroVisual() {
  const doubled = [...LINES, ...LINES]

  return (
    <div className="absolute inset-0 overflow-hidden bg-[#12151c]" aria-hidden>
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage:
            'radial-gradient(ellipse 55% 50% at 78% 42%, rgba(12,107,107,0.42), transparent 68%)',
        }}
      />

      {/* Code column — right half on desktop */}
      <div className="absolute inset-y-0 right-0 w-full overflow-hidden pt-20 pl-6 sm:pl-10 lg:w-[58%] lg:pl-4">
        <div className="code-drift absolute inset-x-0 top-0">
          {doubled.map((line, i) => (
            <Line key={i} line={line} i={i % LINES.length} />
          ))}
        </div>
      </div>

      <div className="pointer-events-none absolute inset-x-0 top-0 h-full overflow-hidden">
        <div className="scan-line absolute inset-x-0 h-28 bg-gradient-to-b from-transparent via-[#5fd4cf]/25 to-transparent" />
      </div>

      {/* Readability veil for copy on the left — soft, not a hard wipe */}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#12151c] from-0% via-[#12151c]/88 via-40% to-transparent to-75%" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-[#12151c] to-transparent" />
    </div>
  )
}
