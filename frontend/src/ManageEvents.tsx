import { Plus } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { errorMessage } from './api'
import { useAuth } from './auth'
import { ConfirmDialog, Dialog, ErrorNotice } from './components'
import { formatDate, formatMoney, hasStarted, seatLabel } from './format'
import { useNow, useResource } from './hooks'
import type { EventDetails, TicketEvent } from './types'

const maxSeats = 2_147_483_647

type Editor =
  | { action: 'create' }
  | { action: 'edit' | 'seats' | 'delete'; event: TicketEvent }

function localInputDate(iso: string) {
  const date = new Date(iso)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 19)
}

function EditorDialog({ title, action, onClose, onSubmit, children }: {
  title: string
  action: string
  onClose: () => void
  onSubmit: (form: FormData) => Promise<void>
  children: ReactNode
}) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const form = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      await onSubmit(form)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog title={title} onClose={onClose} busy={pending}>
      <form className="form-stack" onSubmit={save}>
        <fieldset className="grid gap-3" disabled={pending}>
          {children}
        </fieldset>
        {error && <ErrorNotice message={error} />}
        <button className="primary-button" disabled={pending}>{pending ? 'Saving…' : action}</button>
      </form>
    </Dialog>
  )
}

function EventEditor({ event, onClose, onSaved }: {
  event?: TicketEvent
  onClose: () => void
  onSaved: (notice: string) => void
}) {
  const { request } = useAuth()
  const initialStart = event ? localInputDate(event.starts_at) : ''

  async function save(form: FormData) {
    const value = (key: string) => String(form.get(key) ?? '').trim()
    const startsAt = value('starts_at')
    const keepStart = event && Date.parse(startsAt) === Date.parse(initialStart)
    const body: EventDetails = {
      code: value('code'),
      name: value('name'),
      venue: value('venue'),
      category: value('category'),
      starts_at: keepStart ? event.starts_at : new Date(startsAt).toISOString(),
      ticket_price: value('ticket_price'),
    }
    if (event) {
      await request('/api/events/' + event.id, { method: 'PUT', body })
      onSaved('Event updated.')
    } else {
      await request('/api/events', { method: 'POST', body: { ...body, seats_available: Number(value('seats')) } })
      onSaved('Event created.')
    }
  }

  return (
    <EditorDialog
      title={event ? 'Edit event' : 'Add event'}
      action={event ? 'Save changes' : 'Create event'}
      onClose={onClose}
      onSubmit={save}
    >
      <label className="field">
        Event code
        <input name="code" required maxLength={40} defaultValue={event?.code} />
      </label>
      <label className="field">
        Event name
        <input name="name" required maxLength={120} defaultValue={event?.name} />
      </label>
      <label className="field">
        Venue
        <input name="venue" required maxLength={160} defaultValue={event?.venue} />
      </label>
      <label className="field">
        Category
        <input name="category" required maxLength={40} defaultValue={event?.category} />
      </label>
      <label className="field">
        Starts at
        <input name="starts_at" type="datetime-local" step="1" required defaultValue={initialStart} aria-describedby="timezone-hint" />
      </label>
      <p className="muted text-sm" id="timezone-hint">Use your local time.</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="field">
          Ticket price (₹)
          <input name="ticket_price" type="number" min="0" max="99999999.99" step="0.01" required defaultValue={event?.ticket_price} />
        </label>
        {!event && (
          <label className="field">
            Initial seats
            <input name="seats" type="number" min="0" max={maxSeats} step="1" required />
          </label>
        )}
      </div>
    </EditorDialog>
  )
}

export function ManageEvents() {
  const { request } = useAuth()
  const events = useResource<TicketEvent[]>('/api/events?include_past=true')
  const [editor, setEditor] = useState<Editor | null>(null)
  const [notice, setNotice] = useState('')
  const now = useNow()

  function saved(message: string) {
    setEditor(null)
    setNotice(message)
    events.reload()
  }

  return (
    <section aria-labelledby="manage-title">
      <div className="page-heading">
        <h1 id="manage-title">Manage events</h1>
        <button className="primary-button" onClick={() => setEditor({ action: 'create' })}>
          <Plus size={18} aria-hidden /> Add event
        </button>
      </div>
      {notice && <p className="success-notice" role="status">{notice}</p>}
      {events.loading && <p className="muted section-state" role="status">Loading events…</p>}
      {events.error && <ErrorNotice message={events.error} retry={events.reload} />}
      {events.data?.length === 0 && <div className="empty-state"><h2>No events to manage</h2></div>}
      <div className="booking-list admin-list">
        {events.data?.map(event => (
          <article className="booking-row admin-row" key={event.id}>
            <div>
              <p className="muted text-sm">{event.code} · {event.category}</p>
              <h2>{event.name}</h2>
              <p className="event-meta">{event.venue} · {formatDate(event.starts_at)}</p>
            </div>
            <div className="booking-cost">
              <strong>{formatMoney(event.ticket_price)}</strong>
              <span>{seatLabel(event.seats_available)}</span>
              {hasStarted(event.starts_at, now) && <span className="pill">Event started</span>}
            </div>
            <div className="admin-actions">
              <button className="secondary-button" onClick={() => setEditor({ action: 'edit', event })}>Edit</button>
              <button className="secondary-button" onClick={() => setEditor({ action: 'seats', event })}>Add seats</button>
              <button className="secondary-button delete-button" onClick={() => setEditor({ action: 'delete', event })}>Delete</button>
            </div>
          </article>
        ))}
      </div>
      {editor?.action === 'create' && <EventEditor onClose={() => setEditor(null)} onSaved={saved} />}
      {editor?.action === 'edit' && <EventEditor event={editor.event} onClose={() => setEditor(null)} onSaved={saved} />}
      {editor?.action === 'seats' && (
        <EditorDialog title="Add seats" action="Add seats" onClose={() => setEditor(null)} onSubmit={async form => {
          await request('/api/events/' + editor.event.id + '/add-seats', {
            method: 'POST',
            body: { seats: Number(form.get('seats')) },
          })
          saved('Seats added.')
        }}>
          <p className="muted">{editor.event.name}</p>
          <label className="field">
            Additional seats
            <input name="seats" type="number" min="1" max={maxSeats} step="1" required />
          </label>
        </EditorDialog>
      )}
      {editor?.action === 'delete' && (
        <ConfirmDialog
          title="Delete event?"
          description={editor.event.name + ' will be removed from the event list. Existing booking records will be kept.'}
          confirmLabel="Delete event"
          closeLabel="Keep event"
          onClose={() => setEditor(null)}
          onConfirm={async () => {
            await request('/api/events/' + editor.event.id, { method: 'DELETE' })
            saved('Event deleted.')
          }}
        />
      )}
    </section>
  )
}
