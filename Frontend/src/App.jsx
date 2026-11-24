import { useEffect } from 'react'
import { Routes, Route, useLocation, matchPath } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import ProtectedRoute from './components/protectedroute'
import Home from './pages/Home'
import Analyze from './pages/Analyze'
import History from './pages/History'
import SubmissionStatus from './pages/SubmissionStatus'
import About from './pages/About'
import Auth from './pages/auth'
import NotFound from './pages/NotFound'
import Assignments from './pages/instructor/Assignments'
import Queue from './pages/instructor/Queue'
import SubmissionDetail from './pages/instructor/SubmissionDetail'
import FunctionDetail from './pages/instructor/FunctionDetail'
import Analytics from './pages/Analytics'
import Users from './pages/admin/Users'

function PageFade({ children }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -6 }}
      transition={{ duration: 0.28, ease: 'easeOut' }}
    >
      {children}
    </motion.div>
  )
}

// Browser tab title for each page, so open tabs and history entries can be told apart
const TITLES = [
  ['/', null],
  ['/about', 'About'],
  ['/login', 'Log in'],
  ['/signup', 'Sign up'],
  ['/analyze', 'Upload'],
  ['/history', 'My submissions'],
  ['/history/:submissionId', 'Submission result'],
  ['/assignments', 'Assignments'],
  ['/assignments/:assignmentId/queue', 'Review queue'],
  ['/submissions/:submissionId', 'Review submission'],
  ['/functions/:functionId', 'Function detail'],
  ['/analytics', 'Analytics'],
  ['/admin/users', 'Users'],
]

function pageTitle(pathname) {
  const hit = TITLES.find(([pattern]) => matchPath(pattern, pathname))
  if (!hit) return 'Page not found · WhoWroteIt'
  return hit[1] ? `${hit[1]} · WhoWroteIt` : 'WhoWroteIt'
}

export default function App() {
  const location = useLocation()

  useEffect(() => {
    document.title = pageTitle(location.pathname)
  }, [location.pathname])

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="flex-1">
        <AnimatePresence mode="wait">
          <Routes location={location} key={location.pathname}>
            <Route
              path="/"
              element={
                <PageFade>
                  <Home />
                </PageFade>
              }
            />
            <Route
              path="/about"
              element={
                <PageFade>
                  <About />
                </PageFade>
              }
            />
            <Route
              path="/login"
              element={
                <PageFade>
                  <Auth key="login" mode="login" />
                </PageFade>
              }
            />
            <Route
              path="/signup"
              element={
                <PageFade>
                  <Auth key="signup" mode="signup" />
                </PageFade>
              }
            />
            <Route
              path="/analyze"
              element={
                <ProtectedRoute roles={['Student']}>
                  <PageFade>
                    <Analyze />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/history"
              element={
                <ProtectedRoute roles={['Student']}>
                  <PageFade>
                    <History />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/history/:submissionId"
              element={
                <ProtectedRoute roles={['Student']}>
                  <PageFade>
                    <SubmissionStatus />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/assignments"
              element={
                <ProtectedRoute roles={['Instructor', 'Admin']}>
                  <PageFade>
                    <Assignments />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/assignments/:assignmentId/queue"
              element={
                <ProtectedRoute roles={['Instructor', 'Admin']}>
                  <PageFade>
                    <Queue />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/submissions/:submissionId"
              element={
                <ProtectedRoute roles={['Instructor', 'Admin']}>
                  <PageFade>
                    <SubmissionDetail />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/functions/:functionId"
              element={
                <ProtectedRoute roles={['Instructor', 'Admin']}>
                  <PageFade>
                    <FunctionDetail />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/analytics"
              element={
                <ProtectedRoute roles={['Instructor', 'Admin']}>
                  <PageFade>
                    <Analytics />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/users"
              element={
                <ProtectedRoute roles={['Admin']}>
                  <PageFade>
                    <Users />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="*"
              element={
                <PageFade>
                  <NotFound />
                </PageFade>
              }
            />
          </Routes>
        </AnimatePresence>
      </main>
      <Footer />
    </div>
  )
}
