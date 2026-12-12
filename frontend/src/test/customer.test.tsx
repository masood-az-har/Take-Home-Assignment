import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import App from '../App'
import { booking, event, json, member, mockApi, storeSession } from './api'

function renderAt(path = '/') {
  render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>)
  return userEvent.setup()
}

it('signs in and loads protected upcoming events with the access token', async () => {
  const fetch = mockApi((url, init) => {
    if (url.pathname === '/api/auth/login') return json(member)
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer member-token')
    return json([event])
  })
  const user = renderAt()
  await user.type(screen.getByLabelText('Email'), 'member@example.com')
  await user.type(screen.getByLabelText('Password'), 'a password')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))

  expect(await screen.findByRole('heading', { name: event.name })).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Manage events' })).not.toBeInTheDocument()
  expect(fetch).toHaveBeenCalledWith('/api/auth/login', expect.objectContaining({
    method: 'POST', body: JSON.stringify({ email: 'member@example.com', password: 'a password' }),
  }))
})

it('offers account registration and opens the event list after success', async () => {
  mockApi((url, init) => {
    if (url.pathname === '/api/auth/register') {
      expect(init.method).toBe('POST')
      return json(member, 201)
    }
    return json([event])
  })
  const user = renderAt()
  await user.click(screen.getByRole('link', { name: 'Create an account' }))
  await user.type(screen.getByLabelText('Email'), 'member@example.com')
  await user.type(screen.getByLabelText('Password'), 'a password')
  await user.click(screen.getByRole('button', { name: 'Create account' }))
  expect(await screen.findByRole('heading', { name: 'Upcoming events' })).toBeVisible()
})

it('applies event filters and submits the chosen ticket count', async () => {
  storeSession()
  let seats = 3
  mockApi((url, init) => {
    if (url.pathname.endsWith('/book')) {
      expect(JSON.parse(init.body as string)).toEqual({ tickets: 2 })
      seats -= 2
      return json(booking, 201)
    }
    if (url.pathname.endsWith('/search')) {
      expect(url.searchParams.get('name')).toBe('Studio')
      expect(url.searchParams.get('category')).toBe('Concert')
    }
    return json([{ ...event, seats_available: seats }])
  })
  const user = renderAt()
  await user.type(screen.getByLabelText('Event name'), 'Studio')
  await user.type(screen.getByLabelText('Category'), 'Concert')
  await user.click(screen.getByRole('button', { name: 'Search events' }))
  await user.click(await screen.findByRole('button', { name: 'Book' }))

  const dialog = screen.getByRole('dialog')
  const quantity = within(dialog).getByLabelText('Tickets')
  await user.clear(quantity)
  await user.type(quantity, '2')
  await user.click(within(dialog).getByRole('button', { name: 'Confirm booking' }))
  expect(await screen.findByText('Booking confirmed.')).toBeVisible()
  expect(await screen.findByText('1 seat left')).toBeVisible()
})

it('disables booking for sold-out and started events', async () => {
  storeSession()
  mockApi(() => json([
    { ...event, seats_available: 0 },
    { ...event, id: 20, name: 'Morning show', starts_at: '2000-01-01T09:00:00Z' },
  ]))
  renderAt()

  const soldOut = await screen.findByRole('article', { name: event.name })
  expect(within(soldOut).getByRole('button', { name: 'Sold out' })).toBeDisabled()
  const started = screen.getByRole('article', { name: 'Morning show' })
  expect(within(started).getByRole('button', { name: 'Event started' })).toBeDisabled()
})

it('includes the full final date when searching by local date', async () => {
  storeSession()
  const fetch = mockApi(() => json([event]))
  const user = renderAt()
  await user.click(screen.getByText('Date and price filters'))
  fireEvent.change(screen.getByLabelText('To date'), { target: { value: '2035-05-23' } })
  await user.click(screen.getByRole('button', { name: 'Search events' }))
  const [url] = fetch.mock.calls.at(-1)!
  const dateTo = new URL(url, 'http://localhost').searchParams.get('date_to')
  const localEnd = new Date(2035, 4, 23, 23, 59, 59).toISOString()
  expect(dateTo).toBe(localEnd.replace('.000Z', '.999999Z'))
})

it('cancels eligible bookings and shows the updated status', async () => {
  storeSession()
  let current = booking
  mockApi((url, init) => {
    if (url.pathname.endsWith('/cancel')) {
      expect(init.method).toBe('POST')
      current = { ...booking, status: 'cancelled' }
      return json(current)
    }
    return json([current, {
      ...booking, id: 13, event: { ...booking.event, starts_at: '2000-01-01T09:00:00Z' },
    }])
  })
  const user = renderAt('/bookings')
  await user.click(await screen.findByRole('button', { name: 'Cancel booking' }))
  const dialog = screen.getByRole('dialog', { name: 'Cancel booking?' })
  await user.click(within(dialog).getByRole('button', { name: 'Cancel booking' }))

  expect(await screen.findByText('Cancelled', { exact: true })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Cancel booking' })).not.toBeInTheDocument()
})
