import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api, ApiError } from './api'
import type { RequestOptions } from './api'
import type { Session } from './types'

const storageKey = 'doorlight.session'

type Auth = {
  session: Session | null
  setSession: (session: Session | null) => void
  request: <T>(path: string, options?: Omit<RequestOptions, 'token'>) => Promise<T>
}

const AuthContext = createContext<Auth | null>(null)

function readSession(): Session | null {
  try {
    const value: Session = JSON.parse(sessionStorage.getItem(storageKey) ?? 'null')
    if (value?.access_token && typeof value.user?.is_admin === 'boolean') return value
  } catch {
    // A damaged session is treated the same way as a signed-out tab.
  }
  return null
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(readSession)
  const token = session?.access_token

  useEffect(() => {
    if (session) sessionStorage.setItem(storageKey, JSON.stringify(session))
    else sessionStorage.removeItem(storageKey)
  }, [session])

  const request = useCallback<Auth['request']>(async (path, options) => {
    try {
      return await api(path, { ...options, token })
    } catch (error) {
      if (token && error instanceof ApiError && error.status === 401) {
        setSession(current => current?.access_token === token ? null : current)
      }
      throw error
    }
  }, [token])

  return <AuthContext.Provider value={{ session, setSession, request }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('AuthProvider is required.')
  return auth
}
