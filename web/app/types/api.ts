export interface Club {
  id: number
  name: string
}

export interface Room {
  id: number
  name: string
  building: string
  capacity: number
}

export interface EventItem {
  id: number
  title: string
  description: string
  club_id: number
  room_id: number
  starts_at: string
  ends_at: string
  capacity: number
  status: string
  club: Club
  room: Room
  free_seats: number
}

export interface EventPage {
  items: EventItem[]
  total: number
  page: number
  size: number
}

export interface User {
  id: number
  email: string
  full_name: string
  role: 'student' | 'organizer' | 'admin'
  clubs: Club[]
}

export interface MyRegistration {
  registration_id: number
  event_id: number
  title: string
  starts_at: string
  ends_at: string
  club: Club
  room: Room
}

export interface Participant {
  user_id: number
  full_name: string
  created_at: string
}

/** Тело формы мероприятия: при создании нужен club_id, при изменении клуб не меняется. */
export interface EventPayload {
  title: string
  description: string
  room_id: number
  starts_at: string
  ends_at: string
  capacity: number
  club_id?: number
}
