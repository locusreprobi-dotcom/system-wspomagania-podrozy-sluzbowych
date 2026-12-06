import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { AUTH_FORBIDDEN_EVENT } from '../api/client'
import { AuthContext } from './AuthContext'
import type { AuthContextValue, AuthStatus } from './AuthContext'
import { fetchCurrentUser, loginRequest, logoutRequest } from './authApi'
import type { Role, User } from './types'

interface AuthState {
  status: AuthStatus
  user: User | null
}

const ANONYMOUS: AuthState = { status: 'anonymous', user: null }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading', user: null })

  useEffect(() => {
    let cancelled = false
    fetchCurrentUser()
      .then((user) => {
        if (!cancelled) setState(user ? { status: 'authenticated', user } : ANONYMOUS)
      })
      .catch(() => {
        if (!cancelled) setState(ANONYMOUS)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    const check = () => {
      fetchCurrentUser()
        .then((user) => {
          if (!user) setState(ANONYMOUS)
        })
        .catch(() => undefined)
    }
    window.addEventListener(AUTH_FORBIDDEN_EVENT, check)
    return () => window.removeEventListener(AUTH_FORBIDDEN_EVENT, check)
  }, [])

  const login = useCallback(async (username: string, password: string) => {
    const user = await loginRequest(username, password)
    setState({ status: 'authenticated', user })
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutRequest()
    } finally {
      setState(ANONYMOUS)
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      ...state,
      login,
      logout,
      hasRole: (...roles: Role[]) => !!state.user && roles.includes(state.user.role),
    }),
    [state, login, logout],
  )

  return <AuthContext value={value}>{children}</AuthContext>
}
