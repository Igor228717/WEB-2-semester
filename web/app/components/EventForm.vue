<script setup lang="ts">
import type { Club, EventPayload, Room } from '~/types/api'

type Initial = {
  title: string
  description: string
  club_id: number
  room_id: number
  date: string
  start: string
  end: string
  capacity: number
}

const props = defineProps<{
  mode: 'create' | 'edit'
  clubs: Club[]
  rooms: Room[]
  initial?: Initial
  submit: (payload: EventPayload) => Promise<void>
}>()

const form = reactive({
  title: props.initial?.title ?? '',
  description: props.initial?.description ?? '',
  club_id: (props.initial?.club_id ?? (props.clubs.length === 1 ? props.clubs[0]!.id : null)) as number | null,
  room_id: (props.initial?.room_id ?? null) as number | null,
  date: props.initial?.date ?? '',
  start: props.initial?.start ?? '18:00',
  end: props.initial?.end ?? '20:00',
  capacity: props.initial?.capacity ?? 30,
})

const room = computed(() => props.rooms.find(r => r.id === form.room_id))

const error = ref('')
const pending = ref(false)
const fieldErrors = reactive<Record<'title' | 'description' | 'room_id' | 'time' | 'capacity' | 'club_id', string>>({
  title: '', description: '', room_id: '', time: '', capacity: '', club_id: '',
})

const FIELD_BY_NAME: Record<string, keyof typeof fieldErrors> = {
  title: 'title',
  description: 'description',
  room_id: 'room_id',
  starts_at: 'time',
  ends_at: 'time',
  capacity: 'capacity',
  club_id: 'club_id',
}

function clearErrors() {
  error.value = ''
  for (const key of Object.keys(fieldErrors) as (keyof typeof fieldErrors)[]) fieldErrors[key] = ''
}

/** Раскладывает `detail` из API по полям формы. */
function showErrors(e: unknown) {
  clearErrors()
  const detail = (e as { data?: { detail?: unknown } } | null)?.data?.detail
  if (typeof detail === 'string') {
    error.value = detail
    return
  }
  if (!Array.isArray(detail)) {
    error.value = 'Не удалось сохранить мероприятие. Попробуйте ещё раз.'
    return
  }
  const rest: string[] = []
  for (const item of detail) {
    const message = String((item as { msg?: unknown } | null)?.msg ?? '').replace(/^Value error, /, '')
    const loc = (item as { loc?: unknown[] } | null)?.loc
    const name = Array.isArray(loc) ? String(loc[loc.length - 1] ?? '') : ''
    const field = FIELD_BY_NAME[name]
    if (field) {
      fieldErrors[field] = message
    }
    else if (message.includes('окончания')) {
      // BR-7 приходит из проверки всей модели, без привязки к полю.
      fieldErrors.time = message
    }
    else {
      rest.push(message)
    }
  }
  error.value = rest.join('; ')
}

function tomsk(date: string, time: string): string {
  return `${date}T${time}:00+07:00`
}

async function onSubmit() {
  clearErrors()
  if (form.title.trim().length < 3) {
    fieldErrors.title = 'Название — не короче 3 символов'
    return
  }
  if (!form.date) {
    fieldErrors.time = 'Укажите дату'
    return
  }
  if (!form.start || !form.end) {
    fieldErrors.time = 'Укажите время начала и окончания'
    return
  }
  if (!form.club_id) {
    fieldErrors.club_id = 'Выберите клуб'
    return
  }
  if (!form.room_id) {
    fieldErrors.room_id = 'Выберите аудиторию'
    return
  }
  if (!form.capacity || form.capacity < 1) {
    fieldErrors.capacity = 'Укажите число мест'
    return
  }

  pending.value = true
  try {
    await props.submit({
      title: form.title.trim(),
      description: form.description.trim(),
      room_id: form.room_id,
      starts_at: tomsk(form.date, form.start),
      ends_at: tomsk(form.date, form.end),
      capacity: form.capacity,
      ...(props.mode === 'create' ? { club_id: form.club_id } : {}),
    })
  }
  catch (e) {
    showErrors(e)
  }
  finally {
    pending.value = false
  }
}
</script>

<template>
  <form class="form form--wide" novalidate @submit.prevent="onSubmit">
    <h1>{{ mode === 'create' ? 'Новое мероприятие' : 'Изменить мероприятие' }}</h1>

    <label class="field">
      <span>Название</span>
      <input v-model.trim="form.title" required minlength="3" maxlength="200">
      <span v-if="fieldErrors.title" class="field__error" role="alert">{{ fieldErrors.title }}</span>
    </label>

    <label class="field">
      <span>Описание</span>
      <textarea v-model.trim="form.description" rows="4" maxlength="5000" />
      <span v-if="fieldErrors.description" class="field__error" role="alert">{{ fieldErrors.description }}</span>
    </label>

    <div class="form__row">
      <label class="field">
        <span>Клуб</span>
        <select v-model.number="form.club_id" required :disabled="mode === 'edit'">
          <option :value="null" disabled>Выберите клуб</option>
          <option v-for="club in clubs" :key="club.id" :value="club.id">{{ club.name }}</option>
        </select>
        <span v-if="mode === 'edit'" class="form__hint">Клуб у существующего мероприятия не меняется</span>
        <span v-if="fieldErrors.club_id" class="field__error" role="alert">{{ fieldErrors.club_id }}</span>
      </label>
      <label class="field">
        <span>Аудитория</span>
        <select v-model.number="form.room_id" required>
          <option :value="null" disabled>Выберите аудиторию</option>
          <option v-for="r in rooms" :key="r.id" :value="r.id">{{ r.name }} — до {{ r.capacity }} мест</option>
        </select>
        <span v-if="fieldErrors.room_id" class="field__error" role="alert">{{ fieldErrors.room_id }}</span>
      </label>
    </div>

    <div class="form__row">
      <label class="field">
        <span>Дата</span>
        <input v-model="form.date" type="date" required>
      </label>
      <label class="field">
        <span>Начало</span>
        <input v-model="form.start" type="time" required>
      </label>
      <label class="field">
        <span>Конец</span>
        <input v-model="form.end" type="time" required>
      </label>
      <label class="field">
        <span>Мест</span>
        <input v-model.number="form.capacity" type="number" required min="1" :max="room?.capacity ?? 1000">
        <span v-if="fieldErrors.capacity" class="field__error" role="alert">{{ fieldErrors.capacity }}</span>
      </label>
    </div>
    <p v-if="fieldErrors.time" class="field__error" role="alert">{{ fieldErrors.time }}</p>

    <p class="form__hint">
      Время — по Томску.
      {{ mode === 'create' ? 'После создания мероприятие уходит на модерацию.' : 'Изменения сразу появятся на странице мероприятия.' }}
    </p>
    <p v-if="error" class="form__error" role="alert">{{ error }}</p>
    <button class="button" :disabled="pending">
      {{ pending ? 'Сохраняем…' : (mode === 'create' ? 'Создать' : 'Сохранить') }}
    </button>
  </form>
</template>
