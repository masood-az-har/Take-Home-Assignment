import { vi } from 'vitest'

export const member = {
  access_token: 'member-token',
  token_type: 'bearer',
  user: { id: 1, email: 'member@example.com', is_admin: false },
}

export const admin = {
  ...member,
  access_token: 'admin-token',
  user: { id: 2, email: 'admin@example.com', is_admin: true },
}

export const event = {
  id: 11,
  code: 'STUDIO',
  name: 'Studio Sessions',
  venue: 'Studio Annex',
  category: 'Concert',
  starts_at: '2035-05-23T18:00:00Z',
  ticket_price: '49.95',
  seats_available: 3,
}

export const booking = {
  id: 12,
  user_id: 1,
  event_id: event.id,
  tickets: 2,
  unit_price: '49.95',
  total_price: '99.90',
  status: 'confirmed',
  booked_at: '2035-05-01T12:00:00Z',
  event: {
    id: event.id,
    name: event.name,
    venue: event.venue,
    category: event.category,
    starts_at: event.starts_at,
    deleted_at: null,
  },
}

export function storeSession(session = member) {
  sessionStorage.setItem('doorlight.session', JSON.stringify(session))
}

export function json(body: unknown, status = 200) {
  return Response.json(body, { status })
}

export function mockApi(resolve: (url: URL, init: RequestInit) => Response) {
  const fetch = vi.fn(async (input: string, init: RequestInit = {}) =>
    resolve(new URL(input, 'http://localhost'), init),
  )
  vi.stubGlobal('fetch', fetch)
  return fetch
}
