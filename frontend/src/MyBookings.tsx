import { MapPin } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from './auth'
import { ConfirmDialog, ErrorNotice } from './components'
import { formatDate, formatMoney, hasStarted } from './format'
import { useNow, useResource } from './hooks'
import type { Booking } from './types'

export function MyBookings() {
  const { request } = useAuth()
  const bookings = useResource<Booking[]>('/api/bookings/me')
  const [selected, setSelected] = useState<Booking | null>(null)
  const [notice, setNotice] = useState('')
  const now = useNow()

  return (
    <section aria-labelledby="bookings-title">
      <div className="page-heading"><h1 id="bookings-title">My bookings</h1></div>
      {notice && <p className="success-notice" role="status">{notice}</p>}
      {bookings.loading && <p className="muted section-state" role="status">Loading bookings…</p>}
      {bookings.error && <ErrorNotice message={bookings.error} retry={bookings.reload} />}
      {bookings.data?.length === 0 && (
        <div className="empty-state">
          <h2>No bookings yet</h2>
          <Link to="/" className="primary-button">Explore events</Link>
        </div>
      )}
      <div className="booking-list">
        {bookings.data?.map(booking => (
          <article key={booking.id} className="booking-row">
            <div>
              <span className={'pill ' + (booking.status === 'confirmed' ? 'pill-confirmed' : '')}>
                {booking.status === 'confirmed' ? 'Confirmed' : 'Cancelled'}
              </span>
              <h2>{booking.event.name}</h2>
              <p className="event-meta"><MapPin size={16} aria-hidden /> {booking.event.venue} · {formatDate(booking.event.starts_at)}</p>
              {booking.event.deleted_at && <p className="muted text-sm">This event was removed by the organizer.</p>}
            </div>
            <div className="booking-cost">
              <strong>{formatMoney(booking.total_price)}</strong>
              <span className="muted">{booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'}</span>
              <span className="muted">Booking #{booking.id}</span>
            </div>
            {booking.status === 'confirmed' && !hasStarted(booking.event.starts_at, now) && (
              <button className="secondary-button" onClick={() => setSelected(booking)}>Cancel booking</button>
            )}
          </article>
        ))}
      </div>
      {selected && <ConfirmDialog
        title="Cancel booking?"
        description={'Your seats for ' + selected.event.name + ' will be released.'}
        confirmLabel="Cancel booking"
        closeLabel="Keep booking"
        onClose={() => setSelected(null)}
        onConfirm={async () => {
          await request('/api/bookings/' + selected.id + '/cancel', { method: 'POST' })
          setSelected(null)
          setNotice('Booking cancelled.')
          bookings.reload()
        }}
      />}
    </section>
  )
}
