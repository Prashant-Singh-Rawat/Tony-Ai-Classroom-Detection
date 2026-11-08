// frontend/src/context/AuthContext.tsx
// University Role-Based Authentication & Session Management
import React, { createContext, useContext, useState, useEffect, type ReactNode } from 'react'

export type UserRole = 'ADMINISTRATOR' | 'FACULTY' | 'INVIGILATOR'

export interface AuthUser {
  id: string
  user_id: string
  name: string
  email: string
  role: UserRole
  department: string
  permissions: string[]
  must_change_password?: boolean
}

export interface AuthContextType {
  user: AuthUser | null
  token: string | null
  isAuthenticated: boolean
  isLoading: boolean
  login: (userId: string, password: string, role?: string) => Promise<{ success: boolean; error?: string }>
  logout: () => void
  changePassword: (oldPassword: string, newPassword: string) => Promise<{ success: boolean; error?: string }>
  hasPermission: (permission: string) => boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/api\/?$/, '')

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)

  // Initialize from localStorage
  useEffect(() => {
    try {
      const storedToken = localStorage.getItem('cv_access_token')
      const storedUser = localStorage.getItem('cv_user')
      if (storedToken && storedUser) {
        setToken(storedToken)
        setUser(JSON.parse(storedUser))
      }
    } catch (e) {
      console.warn('Failed to restore auth session:', e)
    } finally {
      setIsLoading(false)
    }
  }, [])

  const login = async (userId: string, password: string, role?: string) => {
    try {
      setIsLoading(true)
      const resp = await fetch(`${BACKEND_URL}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          password: password,
          role: role || undefined,
        }),
      })

      const data = await resp.json()
      if (!resp.ok) {
        return { success: false, error: data.detail || 'Authentication failed. Please verify credentials.' }
      }

      setToken(data.access_token)
      setUser(data.user)
      localStorage.setItem('cv_access_token', data.access_token)
      localStorage.setItem('cv_refresh_token', data.refresh_token)
      localStorage.setItem('cv_user', JSON.stringify(data.user))

      return { success: true }
    } catch (err: any) {
      return { success: false, error: err.message || 'Network error connecting to university auth server.' }
    } finally {
      setIsLoading(false)
    }
  }

  const logout = () => {
    const refreshToken = localStorage.getItem('cv_refresh_token')
    if (refreshToken && token) {
      fetch(`${BACKEND_URL}/api/auth/logout`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ refresh_token: refreshToken }),
      }).catch(() => {})
    }

    setUser(null)
    setToken(null)
    localStorage.removeItem('cv_access_token')
    localStorage.removeItem('cv_refresh_token')
    localStorage.removeItem('cv_user')
  }

  const changePassword = async (oldPassword: string, newPassword: string) => {
    if (!token) return { success: false, error: 'Not authenticated.' }
    try {
      const resp = await fetch(`${BACKEND_URL}/api/auth/change-password`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
      })
      const data = await resp.json()
      if (!resp.ok) {
        return { success: false, error: data.detail || 'Password change failed.' }
      }
      if (user) {
        const updatedUser = { ...user, must_change_password: false }
        setUser(updatedUser)
        localStorage.setItem('cv_user', JSON.stringify(updatedUser))
      }
      return { success: true }
    } catch (err: any) {
      return { success: false, error: err.message || 'Network error during password update.' }
    }
  }

  const hasPermission = (permission: string): boolean => {
    if (!user) return false
    if (user.role === 'ADMINISTRATOR') return true
    return user.permissions?.includes(permission) || false
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!user && !!token,
        isLoading,
        login,
        logout,
        changePassword,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
