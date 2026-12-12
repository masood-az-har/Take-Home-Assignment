import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { api, errorMessage } from './api'
import { useAuth } from './auth'
import { ErrorNotice } from './components'
import type { Session } from './types'

export function AuthPage({ register = false }: { register?: boolean }) {
  const { session, setSession } = useAuth()
  const location = useLocation()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const title = register ? 'Create account' : 'Sign in'
  const from = location.state?.from
  if (session) return <Navigate to={typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') ? from : '/'} replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const result = await api<Session>(register ? '/api/auth/register' : '/api/auth/login', {
        method: 'POST',
        body: { email: form.get('email'), password: form.get('password') },
      })
      setSession(result)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-panel" aria-labelledby="auth-title">
        <h1 id="auth-title">{title}</h1>
        <p className="muted">{register ? 'Book tickets and manage your reservations.' : 'Find events and manage your bookings.'}</p>
        <form className="form-stack" onSubmit={submit}>
          <label className="field">
            Email
            <input name="email" type="email" autoComplete="email" required maxLength={254} />
          </label>
          <label className="field">
            Password
            <input
              name="password"
              type="password"
              autoComplete={register ? 'new-password' : 'current-password'}
              required
              minLength={register ? 8 : 1}
              maxLength={128}
              aria-describedby={register ? 'password-hint' : undefined}
            />
          </label>
          {register && <p id="password-hint" className="muted text-sm">Use at least 8 characters.</p>}
          {error && <ErrorNotice message={error} />}
          <button className="primary-button w-full" disabled={busy}>{busy ? 'Please wait…' : title}</button>
        </form>
        <p className="auth-switch">
          {register ? 'Already registered? ' : 'New to Doorlight? '}
          <Link to={register ? '/sign-in' : '/register'} state={location.state}>
            {register ? 'Sign in' : 'Create an account'}
          </Link>
        </p>
      </section>
    </div>
  )
}
