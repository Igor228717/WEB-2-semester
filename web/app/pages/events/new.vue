<script setup lang="ts">
import type { Club, EventItem, EventPayload, Room } from '~/types/api'

definePageMeta({ middleware: 'organizer' })
useSeoMeta({ title: 'Новое мероприятие', robots: 'noindex' })

const requestFetch = useRequestFetch()
const { data: options, error: optionsError } = await useAsyncData('event-form-options', () =>
  requestFetch<{ clubs: Club[], rooms: Room[] }>('/bff/event-form'),
)

if (optionsError.value || !options.value) {
  throw createError({
    status: 502,
    statusText: 'Bad Gateway',
    message: 'Не удалось загрузить форму',
    fatal: true,
  })
}

async function create(payload: EventPayload) {
  const created = await $fetch<EventItem>('/bff/events', { method: 'POST', body: payload })
  await navigateTo(`/events/${created.id}`)
}
</script>

<template>
  <EventForm
    mode="create"
    :clubs="options?.clubs ?? []"
    :rooms="options?.rooms ?? []"
    :submit="create"
  />
</template>
