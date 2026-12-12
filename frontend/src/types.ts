export type User = {
  id: number
  email: string
  is_admin: boolean
}

export type Session = {
  access_token: string
  token_type: 'bearer'
  user: User
}

export type EventDetails = {
  code: string
  name: string
  venue: string
  category: string
  starts_at: string
  ticket_price: string
}

export type TicketEvent = EventDetails & {
  id: number
  seats_available: number
}

export type Booking = {
  id: number
  user_id: number
  event_id: number
  tickets: number
  unit_price: string
  total_price: string
  status: 'confirmed' | 'cancelled'
  booked_at: string
  event: Pick<TicketEvent, 'id' | 'name' | 'venue' | 'category' | 'starts_at'> & {
    deleted_at: string | null
  }
}
