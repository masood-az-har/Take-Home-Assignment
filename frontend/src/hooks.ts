import { useEffect, useState } from 'react'
import { errorMessage } from './api'
import { useAuth } from './auth'

type Resource<T> = {
  data: T | null
  error: string
  loading: boolean
}

export function useResource<T>(path: string) {
  const { request } = useAuth()
  const [revision, setRevision] = useState(0)
  const [state, setState] = useState<Resource<T>>({ data: null, error: '', loading: true })

  useEffect(() => {
    const controller = new AbortController()
    setState({ data: null, error: '', loading: true })
    request<T>(path, { signal: controller.signal }).then(
      data => {
        if (!controller.signal.aborted) setState({ data, error: '', loading: false })
      },
      error => {
        if (!controller.signal.aborted) {
          setState({ data: null, error: errorMessage(error), loading: false })
        }
      },
    )
    return () => controller.abort()
  }, [path, request, revision])

  return { ...state, reload: () => setRevision(value => value + 1) }
}

export function useNow() {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [])
  return now
}
