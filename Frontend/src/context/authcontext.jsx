import { createContext, useContext, useEffect, useState } from 'react'
import { loginUser, signupUser, logoutUser, getSession, restoreSession } from '../services/auth'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(getSession())
  const [ready, setReady] = useState(false)
  const [expired, setExpired] = useState(false)

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      const restored = await restoreSession()
      if (!cancelled) {
        setUser(restored.user)
        setExpired(restored.expired)
        setReady(true)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  const login = async (creds) => {
    const u = await loginUser(creds)
    setUser(u)
    setExpired(false)
    return u
  }

  const signup = async (data) => {
    const u = await signupUser(data)
    setUser(u)
    return u
  }

  const logout = () => {
    logoutUser()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, ready, expired, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
