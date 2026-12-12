const origin = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export type RequestOptions = {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  token?: string
  idempotencyKey?: string
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly detail?: Record<string, unknown>) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, token, idempotencyKey } = options
  const headers = new Headers({ Accept: 'application/json' })
  if (token) headers.set('Authorization', 'Bearer ' + token)
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  if (idempotencyKey) headers.set('Idempotency-Key', idempotencyKey)

  const response = await fetch(origin + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal,
  })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    const fields = detail && typeof detail === 'object' && !Array.isArray(detail)
      ? detail as Record<string, unknown>
      : undefined
    const message = typeof detail === 'string'
      ? detail
      : typeof fields?.message === 'string'
        ? fields.message
      : Array.isArray(detail)
        ? detail.map(({ msg }: { msg: string }) => msg).join(' ')
        : 'The request could not be completed.'
    throw new ApiError(response.status, message, fields)
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  return 'Could not reach Doorlight. Check your connection and try again.'
}
