import { Routes, Route, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import ProtectedRoute from './components/protectedroute'
import Home from './pages/Home'
import Analyze from './pages/Analyze'
import History from './pages/History'
import About from './pages/About'
import Auth from './pages/auth'
import NotFound from './pages/NotFound'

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

export default function App() {
  const location = useLocation()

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
                <ProtectedRoute>
                  <PageFade>
                    <Analyze />
                  </PageFade>
                </ProtectedRoute>
              }
            />
            <Route
              path="/history"
              element={
                <ProtectedRoute>
                  <PageFade>
                    <History />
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
