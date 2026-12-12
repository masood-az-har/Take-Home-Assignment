import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import App from '../App'
import { admin, event, json, mockApi, storeSession } from './api'

function renderAdmin() {
  render(<MemoryRouter initialEntries={['/manage']}><App /></MemoryRouter>)
  return userEvent.setup()
}

it('protects event management from non-admin accounts', async () => {
  storeSession()
  const fetch = mockApi(() => json([event]))
  renderAdmin()
  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Add event' })).not.toBeInTheDocument()
  expect(fetch.mock.calls.map(([path]) => path)).toEqual(['/api/events'])
})

it('creates an event and edits its details through the admin forms', async () => {
  storeSession(admin)
  let events: (typeof event)[] = []
  mockApi((url, init) => {
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer admin-token')
    if (init.method === 'POST') {
      const payload = JSON.parse(init.body as string)
      expect(payload).toMatchObject({ code: 'STUDIO', seats_available: 3, ticket_price: '49.95' })
      events = [{ ...payload, id: event.id }]
      return json(events[0], 201)
    }
    if (init.method === 'PUT') {
      const payload = JSON.parse(init.body as string)
      expect(payload).not.toHaveProperty('seats_available')
      events = [{ ...events[0], ...payload }]
      return json(events[0])
    }
    expect(url.searchParams.get('include_past')).toBe('true')
    return json(events)
  })

  const user = renderAdmin()
  await user.click(await screen.findByRole('button', { name: 'Add event' }))
  const add = within(screen.getByRole('dialog', { name: 'Add event' }))
  await user.type(add.getByLabelText('Event code'), event.code)
  await user.type(add.getByLabelText('Event name'), event.name)
  await user.type(add.getByLabelText('Venue'), event.venue)
  await user.type(add.getByLabelText('Category'), event.category)
  fireEvent.change(add.getByLabelText('Starts at'), { target: { value: '2035-05-23T18:00' } })
  await user.type(add.getByLabelText('Ticket price (₹)'), event.ticket_price)
  await user.type(add.getByLabelText('Initial seats'), '3')
  await user.click(add.getByRole('button', { name: 'Create event' }))

  await user.click(await screen.findByRole('button', { name: 'Edit' }))
  const edit = within(screen.getByRole('dialog', { name: 'Edit event' }))
  await user.clear(edit.getByLabelText('Event name'))
  await user.type(edit.getByLabelText('Event name'), 'Studio Late Show')
  await user.click(edit.getByRole('button', { name: 'Save changes' }))
  expect(await screen.findByRole('heading', { name: 'Studio Late Show' })).toBeVisible()
})

it('adds seats and asks for confirmation before deleting an event', async () => {
  storeSession(admin)
  let events = [event]
  const fetch = mockApi((url, init) => {
    if (url.pathname.endsWith('/add-seats')) {
      expect(JSON.parse(init.body as string)).toEqual({ seats: 5 })
      events = [{ ...event, seats_available: 8 }]
      return json(events[0])
    }
    if (init.method === 'DELETE') {
      events = []
      return new Response(null, { status: 204 })
    }
    return json(events)
  })
  const user = renderAdmin()

  await user.click(await screen.findByRole('button', { name: 'Add seats' }))
  const seats = within(screen.getByRole('dialog', { name: 'Add seats' }))
  await user.type(seats.getByLabelText('Additional seats'), '5')
  await user.click(seats.getByRole('button', { name: 'Add seats' }))
  expect(await screen.findByText('8 seats left')).toBeVisible()

  await user.click(screen.getByRole('button', { name: 'Delete' }))
  expect(fetch.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(false)
  const remove = within(screen.getByRole('dialog', { name: 'Delete event?' }))
  await user.click(remove.getByRole('button', { name: 'Delete event' }))
  expect(await screen.findByText('Event deleted.')).toBeVisible()
  expect(await screen.findByRole('heading', { name: 'No events to manage' })).toBeVisible()
})

it('preserves the stored start time when editing unrelated details', async () => {
  storeSession(admin)
  const preciseEvent = { ...event, starts_at: '2035-05-23T18:00:00.123456Z' }
  const fetch = mockApi((_url, init) => json(init.method === 'PUT' ? preciseEvent : [preciseEvent]))
  const user = renderAdmin()
  await user.click(await screen.findByRole('button', { name: 'Edit' }))
  const edit = within(screen.getByRole('dialog', { name: 'Edit event' }))
  await user.clear(edit.getByLabelText('Venue'))
  await user.type(edit.getByLabelText('Venue'), 'Main Hall')
  await user.click(edit.getByRole('button', { name: 'Save changes' }))
  await screen.findByText('Event updated.')

  const request = fetch.mock.calls.find(([, init]) => init?.method === 'PUT')
  expect(JSON.parse(request?.[1]?.body as string).starts_at).toBe(preciseEvent.starts_at)
})
