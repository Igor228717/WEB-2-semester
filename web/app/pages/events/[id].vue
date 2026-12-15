<script setup lang="ts">
import type { EventItem, Participant } from '~/types/api'

const route = useRoute()
const config = useRuntimeConfig()
const user = useUser()
const requestFetch = useRequestFetch()

// useRequestFetch пересылает cookie при SSR: организатор видит свой черновик
// и после перезагрузки страницы, а для посторонних API отвечает 404.
const { data: event, error, refresh } = await useAsyncData(
  `event-${route.params.id}`,
  () => requestFetch<EventItem>(`/api/events/${route.params.id}`),
)

if (error.value) {
  const notFound = error.value.status === 404 || error.value.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого мероприятия нет' : 'Не удалось загрузить мероприятие',
    fatal: true,
  })
}

const STATUS: Record<string, string> = {
  pending: 'На модерации',
  rejected: 'Отклонено',
  cancelled: 'Отменено',
}

const canManage = computed(() =>
  !!user.value && !!event.value && (
    user.value.role === 'admin'
    || (user.value.role === 'organizer' && user.value.clubs.some(c => c.id === event.value!.club_id))
  ),
)

// Список участников запрашивается только в браузере: в HTML от сервера его нет.
const { data: participants, error: participantsError } = await useFetch<Participant[]>(
  () => `/bff/events/${route.params.id}/participants`,
  { server: false, immediate: canManage.value },
)

const when = computed(() =>
    event.value ? `${formatDate(event.value.starts_at)}, ${formatTimeRange(event.value.starts_at, event.value.ends_at)}` : '',
)

const description = computed(() =>
    event.value ? `${when.value}, ${event.value.room.name}. ${event.value.description}` : '',
)

useSeoMeta({
  title: () => event.value?.title,
  description,
  ogTitle: () => event.value?.title,
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogImageWidth: 1200,
  ogImageHeight: 630,
  ogUrl: () => `${config.public.siteUrl}/events/${route.params.id}`,
  ogType: 'website',
  ogSiteName: 'WEB-ОИС',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <article v-if="event" class="event">
    <NuxtLink to="/" class="back">← Вся афиша</NuxtLink>
    <p v-if="event.status !== 'published'" class="badge">{{ STATUS[event.status] ?? event.status }}</p>
    <p class="card__club">{{ event.club?.name }}</p>
    <h1>{{ event.title }}</h1>

    <dl class="facts">
      <dt>Когда</dt>
      <dd>{{ when }}</dd>
      <dt>Где</dt>
      <dd>{{ event.room?.name }}, {{ event.room?.building }}</dd>
      <dt>Места</dt>
      <dd class="seats" :class="{ 'seats--none': event.free_seats <= 0 }">
        {{ seatsLabel(event.free_seats) }} из {{ event.capacity }}
      </dd>
    </dl>

    <p class="event__description">{{ event.description }}</p>

    <div class="event__actions">
      <RegisterButton v-if="event.status === 'published'" :event="event" @changed="refresh()" />
      <NuxtLink v-if="canManage" class="button button--ghost" :to="`/events/${event.id}/edit`">
        Изменить
      </NuxtLink>
    </div>

    <section v-if="canManage" class="participants">
      <h2>Участники{{ participants ? ` (${participants.length})` : '' }}</h2>
      <p v-if="participantsError" class="form__error" role="alert">
        Не удалось загрузить список участников
      </p>
      <p v-else-if="!participants?.length" class="empty">Пока никто не записался.</p>
      <ol v-else class="participants__list">
        <li v-for="person in participants" :key="person.user_id" class="participants__item">
          <span>{{ person.full_name }}</span>
          <time :datetime="person.created_at">{{ formatMoment(person.created_at) }}</time>
        </li>
      </ol>
    </section>
  </article>
</template>
