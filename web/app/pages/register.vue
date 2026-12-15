<script setup lang="ts">
import type { User } from '~/types/api'

const route = useRoute()
const user = useUser()

const fullName = ref('')
const email = ref('')
const password = ref('')
const generalError = ref('')
const pending = ref(false)

const fieldErrors = reactive({ full_name: '', email: '', password: '' })

const next = computed(() => {
  const value = String(route.query.next ?? '/')
  return value.startsWith('/') && !value.startsWith('//') && !value.startsWith('/\\') ? value : '/'
})

function clearErrors() {
  generalError.value = ''
  fieldErrors.full_name = ''
  fieldErrors.email = ''
  fieldErrors.password = ''
}

/** Ошибки API — рядом с полем, к которому они относятся. */
function showErrors(e: unknown) {
  clearErrors()
  const failure = e as { status?: number, statusCode?: number, data?: { detail?: unknown } } | null
  const status = failure?.status ?? failure?.statusCode
  const detail = failure?.data?.detail

  if (status === 409) {
    fieldErrors.email = 'Этот email уже зарегистрирован'
    return
  }

  if (Array.isArray(detail)) {
    const rest: string[] = []
    for (const item of detail) {
      const loc = (item as { loc?: unknown[] } | null)?.loc
      const name = Array.isArray(loc) ? String(loc[loc.length - 1] ?? '') : ''
      if (name === 'email') fieldErrors.email = 'Проверьте адрес почты'
      else if (name === 'password') fieldErrors.password = 'Пароль — не короче 15 символов'
      else if (name === 'full_name') fieldErrors.full_name = 'Имя — не короче 2 символов'
      else rest.push(String((item as { msg?: unknown } | null)?.msg ?? '').replace(/^Value error, /, ''))
    }
    generalError.value = rest.join('; ')
    return
  }

  generalError.value = typeof detail === 'string'
    ? detail
    : 'Не удалось зарегистрироваться. Попробуйте ещё раз.'
}

async function submit() {
  clearErrors()
  pending.value = true
  try {
    // Один запрос в BFF: он создаёт пользователя и сразу входит под ним.
    user.value = await $fetch<User>('/bff/register', {
      method: 'POST',
      body: { full_name: fullName.value, email: email.value, password: password.value },
    })
    await navigateTo(next.value)
  }
  catch (e) {
    showErrors(e)
  }
  finally {
    pending.value = false
  }
}

useSeoMeta({ title: 'Регистрация', robots: 'noindex' })
</script>

<template>
  <form class="form" novalidate @submit.prevent="submit">
    <h1>Регистрация</h1>

    <label class="field">
      <span>Имя и фамилия</span>
      <input v-model.trim="fullName" name="name" autocomplete="name" required minlength="2" maxlength="200">
      <span v-if="fieldErrors.full_name" class="field__error" role="alert">{{ fieldErrors.full_name }}</span>
    </label>

    <label class="field">
      <span>Email</span>
      <input v-model.trim="email" type="email" autocomplete="username" required>
      <span v-if="fieldErrors.email" class="field__error" role="alert">{{ fieldErrors.email }}</span>
    </label>

    <label class="field">
      <span>Пароль</span>
      <input
        v-model="password"
        type="password"
        autocomplete="new-password"
        required
        minlength="15"
        maxlength="128"
      >
      <span v-if="fieldErrors.password" class="field__error" role="alert">{{ fieldErrors.password }}</span>
      <span class="form__hint">Не короче 15 символов.</span>
    </label>

    <p v-if="generalError" class="form__error" role="alert">{{ generalError }}</p>
    <button class="button" :disabled="pending">{{ pending ? 'Создаём…' : 'Зарегистрироваться' }}</button>

    <p class="form__hint">
      Уже есть аккаунт?
      <NuxtLink :to="{ path: '/login', query: { next } }">Войти</NuxtLink>
    </p>
  </form>
</template>
