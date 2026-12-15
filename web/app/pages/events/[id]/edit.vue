<script setup lang="ts">
import type { Club, EventItem, EventPayload, Room } from '~/types/api'

definePageMeta({ middleware: 'organizer' })
useSeoMeta({ title: 'Изменение мероприятия', robots: 'noindex' })

const route = useRoute()
const id = String(route.params.id)
const user = useUser()
const requestFetch = useRequestFetch()

const { data: event, error: eventError } = await useAsyncData(
  `edit-event-${id}`,
  () => requestFetch<EventItem>(`/api/events/${id}`),
)
const { data: options, error: optionsError } = await useAsyncData(
  `edit-options-${id}`,
  () => requestFetch<{ clubs: Club[], rooms: Room[] }>('/bff/event-form'),
)

if (eventError.value) {
  const notFound = eventError.value.status === 404 || eventError.value.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого мероприятия нет' : 'Не удалось загрузить мероприятие',
    fatal: true,
  })
}

if (optionsError.value || !options.value) {
  throw createError({
    status: 502,
    statusText: 'Bad Gateway',
    message: 'Не удалось загрузить форму',
    fatal: true,
  })
}

const canManage = computed(() =>
  !!user.value && !!event.value && (
    user.value.role === 'admin'
    || (user.value.role === 'organizer' && user.value.clubs.some(c => c.id === event.value!.club_id))
  ),
)

if (!canManage.value) {
  throw createError({
    status: 403,
    statusText: 'Forbidden',
    message: 'Изменять мероприятие могут администратор и организаторы его клуба',
    fatal: true,
  })
}

const initial = computed(() => {
  if (!event.value) return undefined
  return {
    title: event.value.title,
    description: event.value.description,
    club_id: event.value.club_id,
    room_id: event.value.room_id,
    date: tomskDate(event.value.starts_at),
    start: tomskTime(event.value.starts_at),
    end: tomskTime(event.value.ends_at),
    capacity: event.value.capacity,
  }
})

async function save(payload: EventPayload) {
  await $fetch(`/bff/events/${id}`, { method: 'PATCH', body: payload })
  await navigateTo(`/events/${id}`)
}
</script>

<template>
  <div>
    <NuxtLink :to="`/events/${id}`" class="back">← К мероприятию</NuxtLink>
    <EventForm
      v-if="event"
      mode="edit"
      :clubs="options?.clubs ?? []"
      :rooms="options?.rooms ?? []"
      :initial="initial"
      :submit="save"
    />
  </div>
</template>
