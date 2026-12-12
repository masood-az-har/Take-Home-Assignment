import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from './api'
import { useAuth } from './auth'
import { Dialog, ErrorNotice } from './components'
import { formatDate, formatTotal, hasStarted, seatLabel } from './format'
import type { Booking, TicketEvent } from './types'

type BookingAttempt = { key: string; tickets: number; unitPrice: string }

const unitPriceFormat = /^\d{1,8}(?:\.\d{1,2})?$/

function loadAttempt(storageKey: string): BookingAttempt | null {
  try {
    const attempt: BookingAttempt | null = JSON.parse(sessionStorage.getItem(storageKey) ?? 'null')
    if (attempt && typeof attempt.key === 'string' && attempt.key &&
      Number.isSafeInteger(attempt.tickets) && attempt.tickets > 0 &&
      typeof attempt.unitPrice === 'string' && unitPriceFormat.test(attempt.unitPrice)) {
      return attempt
    }
  } catch {
    // An unreadable entry cannot be retried.
  }
  return null
}

export function BookDialog({
  event, now, onClose, onBooked, onRefresh, onUnavailable,
}: {
  event: TicketEvent
  now: number
  onClose: () => void
  onBooked: (booking: Booking) => void
  onRefresh: () => void
  onUnavailable: (message: string) => void
}) {
  const { request, session } = useAuth()
  const storageKey = 'doorlight.booking.' + session?.user.id + '.' + event.id
  const [attempt, setAttempt] = useState(() => loadAttempt(storageKey))
  const [quantity, setQuantity] = useState(() => String(attempt?.tickets ?? 1))
  const [updatedPrice, setUpdatedPrice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const tickets = Number(quantity)
  const unitPrice = attempt?.unitPrice ?? updatedPrice ?? event.ticket_price
  const started = hasStarted(event.starts_at, now)
  const valid = Number.isInteger(tickets) && tickets >= 1 && tickets <= event.seats_available
  const canSubmit = !busy && (attempt !== null || (valid && !started))

  function saveAttempt(next: BookingAttempt | null) {
    setAttempt(next)
    try {
      if (next) sessionStorage.setItem(storageKey, JSON.stringify(next))
      else sessionStorage.removeItem(storageKey)
    } catch {
      // The open dialog can still reuse the same key if browser storage is unavailable.
    }
  }

  async function submit(submission: FormEvent<HTMLFormElement>) {
    submission.preventDefault()
    if (!canSubmit) return
    const pending = attempt ?? { key: crypto.randomUUID(), tickets, unitPrice }
    saveAttempt(pending)
    setBusy(true)
    setError('')

    try {
      const booking = await request<Booking>('/api/events/' + event.id + '/book', {
        method: 'POST',
        body: { tickets: pending.tickets, expected_unit_price: pending.unitPrice },
        idempotencyKey: pending.key,
      })
      saveAttempt(null)
      onBooked(booking)
    } catch (failure) {
      // Keep the attempt when the response does not establish whether it was processed.
      if (!(failure instanceof ApiError) || ![404, 409, 422].includes(failure.status)) return
      saveAttempt(null)
      if (failure.status === 404) {
        onUnavailable(failure.message)
        return
      }

      setError(failure.message)
      if (failure.status === 409) {
        const newPrice = failure.detail?.current_unit_price
        if (failure.detail?.code === 'ticket_price_changed' &&
          typeof newPrice === 'string' && unitPriceFormat.test(newPrice)) {
          setUpdatedPrice(newPrice)
        }
        onRefresh()
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog title={event.name} onClose={onClose} busy={busy}>
      <p className="dialog-meta">{formatDate(event.starts_at)} · {event.venue}</p>
      <form className="form-stack" onSubmit={submit}>
        <label className="field">
          Tickets
          <input type="number" name="tickets" required min="1" step="1" max={event.seats_available}
            value={quantity} onChange={event => setQuantity(event.target.value)} disabled={busy || attempt !== null} />
        </label>
        <div className="order-total">
          <span>{started ? 'Event started' : seatLabel(event.seats_available)}</span>
          {(valid || attempt) && <strong>Total {formatTotal(unitPrice, tickets)}</strong>}
        </div>
        {error && <ErrorNotice message={error} />}
        {attempt && !busy && (
          <>
            <ErrorNotice message="We could not verify this booking. Retry this booking or check My bookings for its status." />
            <Link className="secondary-button" to="/bookings">View My bookings</Link>
          </>
        )}
        <button className="primary-button" disabled={!canSubmit}>
          {busy ? 'Booking…' : attempt ? 'Retry booking' : 'Confirm booking'}
        </button>
      </form>
    </Dialog>
  )
}
