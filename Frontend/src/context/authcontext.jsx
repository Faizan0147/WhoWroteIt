import { createContext, useContext, useState } from 'react'
import { loginUser, signupUser, logoutUser, getSession } from '../services/auth'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(getSession())

  const login = async (creds) => setUser(await loginUser(creds))
  const signup = async (data) => setUser(await signupUser(data))
  const logout = () => {
    logoutUser()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}