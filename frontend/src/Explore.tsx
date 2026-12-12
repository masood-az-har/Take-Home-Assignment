import { CalendarDays, MapPin, Search, Ticket } from 'lucide-react'
import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, errorMessage } from './api'
import { useAuth } from './auth'
import { Dialog, ErrorNotice } from './components'
import { formatDate, formatDay, formatMoney, formatMonth, formatTotal, hasStarted, seatLabel } from './format'
import { useNow, useResource } from './hooks'
import type { TicketEvent } from './types'

const categories = ['Concert', 'Conference', 'Sports', 'Theatre']

function searchPath(form: FormData) {
  const query = new URLSearchParams()
  for (const [key, value] of form.entries()) {
    if (typeof value !== 'string' || !value.trim()) continue
    if (key === 'date_from' || key === 'date_to') {
      const endOfDay = key === 'date_to'
      const time = endOfDay ? '23:59:59' : '00:00:00'
      const utc = new Date(value + 'T' + time).toISOString()
      query.set(key, endOfDay ? utc.replace('.000Z', '.999999Z') : utc)
    } else {
      query.set(key, value.trim())
    }
  }
  return query.size ? '/api/events/search?' + query.toString() : '/api/events'
}

function Filters({ onSearch }: { onSearch: (path: string) => void }) {
  const categoryList = useId()
  return (
    <form
      className="filter-panel"
      aria-label="Find events"
      onSubmit={event => {
        event.preventDefault()
        onSearch(searchPath(new FormData(event.currentTarget)))
      }}
      onReset={() => onSearch('/api/events')}
    >
      <div className="filter-grid">
        <label className="field">Event name<input name="name" placeholder="Search by name" maxLength={120} /></label>
        <label className="field">Venue<input name="venue" placeholder="Any venue" maxLength={160} /></label>
        <label className="field">
          Category
          <input name="category" list={categoryList} placeholder="Any category" maxLength={40} />
          <datalist id={categoryList}>
            {categories.map(category => <option key={category} value={category} />)}
          </datalist>
        </label>
        <button className="primary-button" type="submit"><Search size={17} aria-hidden /> Search events</button>
      </div>
      <div className="filter-options">
        <details>
          <summary>Date and price filters</summary>
          <div className="advanced-grid">
            <label className="field">From date<input name="date_from" type="date" /></label>
            <label className="field">To date<input name="date_to" type="date" /></label>
            <label className="field">Min price (₹)<input name="price_min" type="number" min="0" max="99999999.99" step="0.01" /></label>
            <label className="field">Max price (₹)<input name="price_max" type="number" min="0" max="99999999.99" step="0.01" /></label>
          </div>
        </details>
        <button className="text-button" type="reset">Clear filters</button>
      </div>
    </form>
  )
}

function EventCard({ event, now, onBook }: { event: TicketEvent; now: number; onBook: () => void }) {
  const titleId = useId()
  const started = hasStarted(event.starts_at, now)
  const soldOut = event.seats_available === 0
  return (
    <article className="event-card" aria-labelledby={titleId}>
      <div className="flex items-start justify-between gap-3">
        <div className="date-block" aria-hidden="true">
          <span>{formatMonth(event.starts_at)}</span>
          <strong>{formatDay(event.starts_at)}</strong>
        </div>
        <span className="pill">{event.category}</span>
      </div>
      <h2 id={titleId}>{event.name}</h2>
      <p className="event-meta"><CalendarDays size={17} aria-hidden /><time dateTime={event.starts_at}>{formatDate(event.starts_at)}</time></p>
      <p className="event-meta"><MapPin size={17} aria-hidden /><span>{event.venue}</span></p>
      <div className="event-footer">
        <div>
          <p className="event-price">{formatMoney(event.ticket_price)}</p>
          <p className="muted text-sm">{seatLabel(event.seats_available)}</p>
        </div>
        <button className="primary-button" disabled={started || soldOut} onClick={onBook}>
          {started ? 'Event started' : soldOut ? 'Sold out' : 'Book'}
        </button>
      </div>
    </article>
  )
}

function BookDialog({
  event, now, onClose, onBooked, onRefresh,
}: {
  event: TicketEvent
  now: number
  onClose: () => void
  onBooked: () => void
  onRefresh: () => void
}) {
  const { request } = useAuth()
  const [quantity, setQuantity] = useState('1')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const tickets = Number(quantity)
  const started = hasStarted(event.starts_at, now)
  const valid = Number.isInteger(tickets) && tickets >= 1 && tickets <= event.seats_available

  async function submit(submission: FormEvent<HTMLFormElement>) {
    submission.preventDefault()
    if (!valid || started || busy) return
    setBusy(true)
    setError('')
    try {
      await request('/api/events/' + event.id + '/book', { method: 'POST', body: { tickets } })
      onBooked()
    } catch (failure) {
      setError(errorMessage(failure))
      if (failure instanceof ApiError && failure.status === 409) onRefresh()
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
            value={quantity} onChange={event => setQuantity(event.target.value)} disabled={busy} />
        </label>
        <div className="order-total">
          <span>{started ? 'Event started' : seatLabel(event.seats_available)}</span>
          {valid && <strong>Total {formatTotal(event.ticket_price, tickets)}</strong>}
        </div>
        {error && <ErrorNotice message={error} />}
        <button className="primary-button" disabled={busy || started || !valid}>
          {busy ? 'Booking…' : 'Confirm booking'}
        </button>
      </form>
    </Dialog>
  )
}

export function Explore() {
  const [path, setPath] = useState('/api/events')
  const [selected, setSelected] = useState<TicketEvent | null>(null)
  const [notice, setNotice] = useState('')
  const events = useResource<TicketEvent[]>(path)
  const now = useNow()
  const activeEvent = events.data?.find(event => event.id === selected?.id) ?? selected

  return (
    <section aria-labelledby="events-title">
      <div className="page-heading">
        <h1 id="events-title">Upcoming events</h1>
      </div>
      <Filters onSearch={next => next === path ? events.reload() : setPath(next)} />
      {notice && <p className="success-notice" role="status"><Ticket size={18} aria-hidden /> {notice}</p>}
      {events.loading && <p className="muted section-state" role="status">Loading events…</p>}
      {events.error && <ErrorNotice message={events.error} retry={events.reload} />}
      {events.data?.length === 0 && (
        <div className="empty-state"><h2>No events found</h2><p className="muted">Try clearing or changing your filters.</p></div>
      )}
      {!!events.data?.length && (
        <>
          <p className="result-count" aria-live="polite">
            {events.data.length} {events.data.length === 1 ? 'event' : 'events'}
          </p>
          <div className="event-grid">
            {events.data.map(event => (
              <EventCard key={event.id} event={event} now={now} onBook={() => {
                setNotice('')
                setSelected(event)
              }} />
            ))}
          </div>
        </>
      )}
      {activeEvent && <BookDialog
        event={activeEvent}
        now={now}
        onClose={() => setSelected(null)}
        onRefresh={events.reload}
        onBooked={() => {
          setSelected(null)
          setNotice('Booking confirmed.')
          events.reload()
        }}
      />}
    </section>
  )
}
