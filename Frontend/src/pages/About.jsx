import { motion } from 'framer-motion'
import { Link } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'

const steps = [
  {
    n: '01',
    title: 'Upload',
    body: 'A student submits a .py file to an assignment. The file is accepted and queued for analysis — nothing is decided yet.',
  },
  {
    n: '02',
    title: 'Parse & classify',
    body: 'Top-level functions are extracted. Twelve style and structure features are stored, and each function is labeled Human or AI_Generated with a confidence score.',
  },
  {
    n: '03',
    title: 'Compare',
    body: 'AST-normalized comparison runs against other analysed submissions on the same assignment to surface structural similarity.',
  },
  {
    n: '04',
    title: 'Review',
    body: 'Instructors open a risk-sorted queue, inspect functions and matches, then override or escalate. When they override, the student can see that final review in History.',
  },
]

const faqs = [
  {
    q: 'Does WhoWroteIt accuse students?',
    a: 'No. It is decision support. Model scores and plagiarism matches help instructors; they are not automatic penalties.',
  },
  {
    q: 'What does “needs review” mean on a function?',
    a: 'When model confidence is below the threshold (default 0.60), that function is marked uncertain for the instructor — not as a hard AI flag.',
  },
  {
    q: 'What can students see vs instructors?',
    a: 'Students upload and track Processing → Complete. They do not see model confidence, function lists, or plagiarism. After an instructor Override, students can open History and see that final verdict plus the instructor’s remark. Full analysis detail stays on the instructor review screens.',
  },
]

export default function About() {
  return (
    <div className="mx-auto max-w-6xl px-4 pb-20 pt-14 sm:px-6 sm:pt-20">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
      >
        <p className="text-sm font-medium uppercase tracking-[0.14em] text-accent">About</p>
        <h1 className="font-display mt-3 max-w-2xl text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
          How <span className="text-accent">WhoWroteIt</span> reads a submission
        </h1>
        <p className="mt-4 max-w-2xl text-lg text-ink-soft">
          Function-level authorship analysis plus AST plagiarism — built for Python programming courses
          where the instructor remains the final authority.
        </p>
      </motion.div>

      <ol className="mt-16 space-y-0">
        {steps.map((s, i) => (
          <motion.li
            key={s.n}
            initial={{ opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-40px' }}
            transition={{ delay: i * 0.05, duration: 0.45 }}
            className="grid gap-3 border-t border-border py-10 md:grid-cols-[5rem_minmax(0,0.35fr)_minmax(0,0.55fr)] md:gap-8"
          >
            <span className="font-display text-2xl font-semibold text-accent">{s.n}</span>
            <h2 className="font-display text-xl font-semibold text-ink sm:text-2xl">{s.title}</h2>
            <p className="text-base leading-relaxed text-ink-soft">{s.body}</p>
          </motion.li>
        ))}
      </ol>

      <section className="mt-8 border-t border-border pt-14">
        <h2 className="font-display text-2xl font-semibold text-ink sm:text-3xl">Common questions</h2>
        <div className="mt-8 space-y-6">
          {faqs.map((f, i) => (
            <motion.div
              key={f.q}
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.05 }}
              className="max-w-3xl"
            >
              <h3 className="text-lg font-semibold text-ink">{f.q}</h3>
              <p className="mt-2 text-ink-soft">{f.a}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <div className="mt-16 flex flex-wrap gap-3">
        <Link to="/login?role=student" className="btn-primary">
          Student login <ArrowRight size={17} />
        </Link>
        <Link to="/login?role=instructor" className="btn-ghost">
          Instructor login
        </Link>
      </div>
    </div>
  )
}
