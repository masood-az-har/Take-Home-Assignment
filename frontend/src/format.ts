const eventDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
const month = new Intl.DateTimeFormat(undefined, { month: 'short' })
const day = new Intl.DateTimeFormat(undefined, { day: 'numeric' })
const rupees = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
})

export const formatDate = (iso: string) => eventDate.format(new Date(iso))
export const formatMonth = (iso: string) => month.format(new Date(iso))
export const formatDay = (iso: string) => day.format(new Date(iso))

export function formatMoney(value: string) {
  const [whole, fraction = ''] = value.split('.')
  const cents = fraction.padEnd(2, '0')
  return rupees.format(BigInt(whole)) + (cents === '00' ? '' : '.' + cents)
}

export function formatTotal(price: string, quantity: number) {
  const [whole, fraction = ''] = price.split('.')
  const total = (BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'))) * BigInt(quantity)
  return formatMoney(String(total / 100n) + '.' + String(total % 100n).padStart(2, '0'))
}

export function seatLabel(seats: number) {
  return seats === 1 ? '1 seat left' : seats.toLocaleString() + ' seats left'
}

export function hasStarted(iso: string, now: number) {
  return Date.parse(iso) <= now
}
