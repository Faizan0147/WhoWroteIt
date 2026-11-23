import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import CodeHeroVisual from '../components/CodeHeroVisual'
import { useAuth } from '../context/authcontext'

// What each visitor can do next: [primary, secondary] hero links and the closing call to action
const NEXT = {
  guest: {
    hero: [['/login?role=student', 'Student login'], ['/login?role=instructor', 'Instructor login']],
    cta: ['New here?', 'Students sign up with their university e-mail. Instructor accounts are created by an admin.',
      '/signup?role=student', 'Create a student account'],
  },
  Student: {
    hero: [['/analyze', 'Upload coursework'], ['/history', 'My submissions']],
    cta: ['Ready to submit?', 'Upload a .py file for your assignment and follow it in History. Your instructor reviews the results.',
      '/analyze', 'Upload a .py file'],
  },
  Instructor: {
    hero: [['/assignments', 'My assignments'], ['/analytics', 'Analytics']],
    cta: ['Ready to review?', "Open an assignment's queue: flagged files and possible plagiarism come first.",
      '/assignments', 'Open my assignments'],
  },
  Admin: {
    hero: [['/admin/users', 'Manage users'], ['/analytics', 'Analytics']],
    cta: ['Manage accounts', 'Create instructor accounts, change roles, and hand over assignments when staff leave.',
      '/admin/users', 'Go to users'],
  },
}

const sections = [
  {
    title: 'Every function gets a signal',
    body: 'WhoWroteIt parses a student .py file, extracts top-level functions, and scores each one as human-written or AI-generated — with confidence the instructor can read.',
  },
  {
    title: 'AST plagiarism across the class',
    body: 'Normalized abstract syntax trees catch renamed copies and structural clones on the same assignment, not just identical text.',
  },
  {
    title: 'Instructors stay in charge',
    body: 'A risk-sorted queue surfaces what needs attention. Accept the verdict, override it, or flag the file for investigation — every decision is recorded, and the model never makes the final call.',
  },
]

export default function Home() {
  const { user } = useAuth()
  const next = NEXT[user?.role] ?? NEXT.guest
  const [[primaryTo, primaryLabel], [secondaryTo, secondaryLabel]] = next.hero
  const [ctaTitle, ctaText, ctaTo, ctaLabel] = next.cta

  return (
    <div>
      {/* Full-bleed hero: brand + one line + CTA + code plane */}
      <section className="relative min-h-[min(92vh,880px)] overflow-hidden text-[#f0f3f6]">
        <CodeHeroVisual />

        <div className="relative z-10 mx-auto flex min-h-[min(92vh,880px)] max-w-6xl flex-col justify-center px-4 py-24 sm:px-6">
          <motion.p
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55 }}
            className="font-display brand-mark text-5xl font-semibold leading-[0.95] tracking-tight sm:text-7xl lg:text-8xl"
          >
            WhoWrote
            <span className="text-[#7ec8c4]">It</span>
          </motion.p>

          <motion.h1
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.12, duration: 0.55 }}
            className="mt-6 max-w-lg font-display text-2xl font-medium leading-snug text-[#d5dde8] sm:text-3xl"
          >
            See which functions look written by a student — and which look generated.
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.22, duration: 0.5 }}
            className="mt-4 max-w-md text-base text-[#9aa8bc] sm:text-lg"
          >
            Decision support for Python coursework: authorship signals, plagiarism matches, instructor review.
          </motion.p>

          {user && (
            <p className="mt-4 text-sm text-[#9aa8bc]">
              Welcome back, <span className="font-medium text-[#e8eef4]">{user.username}</span>.
            </p>
          )}

          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.34, duration: 0.5 }}
            className="mt-10 flex flex-wrap gap-3"
          >
            <Link
              to={primaryTo}
              className="inline-flex items-center gap-2 rounded-md bg-[#0c6b6b] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#084848]"
            >
              {primaryLabel} <ArrowRight size={17} />
            </Link>
            <Link
              to={secondaryTo}
              className="inline-flex items-center gap-2 rounded-md border border-white/25 bg-white/5 px-5 py-3 text-sm font-medium text-[#e8eef4] transition hover:border-white/40 hover:bg-white/10"
            >
              {secondaryLabel}
            </Link>
          </motion.div>
        </div>
      </section>

      {/* One job per section */}
      <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6 sm:py-28">
        <motion.h2
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-80px' }}
          transition={{ duration: 0.5 }}
          className="font-display max-w-xl text-3xl font-semibold tracking-tight text-ink sm:text-4xl"
        >
          Built for the lab desk, not a chatbot demo.
        </motion.h2>

        <div className="mt-14 space-y-16">
          {sections.map((s, i) => (
            <motion.div
              key={s.title}
              initial={{ opacity: 0, y: 28 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: '-60px' }}
              transition={{ delay: i * 0.06, duration: 0.5 }}
              className="grid gap-4 border-t border-border pt-8 md:grid-cols-[minmax(0,0.42fr)_minmax(0,0.58fr)] md:gap-10"
            >
              <h3 className="font-display text-xl font-semibold text-ink sm:text-2xl">{s.title}</h3>
              <p className="max-w-xl text-base leading-relaxed text-ink-soft sm:text-lg">{s.body}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section className="border-t border-border bg-[#dde4eb]/60">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-8 px-4 py-16 sm:flex-row sm:items-center sm:px-6 sm:py-20">
          <div>
            <h2 className="font-display text-2xl font-semibold text-ink sm:text-3xl">{ctaTitle}</h2>
            <p className="mt-2 max-w-md text-ink-soft">{ctaText}</p>
          </div>
          <Link to={ctaTo} className="btn-primary shrink-0">
            {ctaLabel} <ArrowRight size={17} />
          </Link>
        </div>
      </section>
    </div>
  )
}
