const TIME_ZONE = 'Asia/Tomsk'

const dayMonth = new Intl.DateTimeFormat('ru-RU', { timeZone: TIME_ZONE, day: 'numeric', month: 'long' })
const weekday = new Intl.DateTimeFormat('ru-RU', { timeZone: TIME_ZONE, weekday: 'short' })
const hourMinute = new Intl.DateTimeFormat('ru-RU', { timeZone: TIME_ZONE, hour: '2-digit', minute: '2-digit' })
const isoDate = new Intl.DateTimeFormat('en-CA', { timeZone: TIME_ZONE })
const plainTime = new Intl.DateTimeFormat('en-GB', {
  timeZone: TIME_ZONE, hour: '2-digit', minute: '2-digit', hour12: false,
})
const plural = new Intl.PluralRules('ru-RU')

export function formatDate(iso: string): string {
  const date = new Date(iso)
  return `${dayMonth.format(date)}, ${weekday.format(date)}`
}

export function formatTimeRange(startIso: string, endIso: string): string {
  return `${hourMinute.format(new Date(startIso))}–${hourMinute.format(new Date(endIso))}`
}

/** «15 декабря, 18:30» по Томску — для времени записи. */
export function formatMoment(iso: string): string {
  const date = new Date(iso)
  return `${dayMonth.format(date)}, ${hourMinute.format(date)}`
}

/** Томская дата в виде YYYY-MM-DD — для `<input type="date">`. */
export function tomskDate(iso: string): string {
  return isoDate.format(new Date(iso))
}

/** Томское время в виде HH:MM — для `<input type="time">`. */
export function tomskTime(iso: string): string {
  return plainTime.format(new Date(iso))
}

export function seatsLabel(free: number): string {
  if (free <= 0) return 'мест нет'
  const word = { one: 'место', few: 'места', many: 'мест', other: 'места' }[plural.select(free)] ?? 'мест'
  return `осталось ${free} ${word}`
}
