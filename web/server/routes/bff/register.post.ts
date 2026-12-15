type User = { id: number, email: string, full_name: string, role: string, clubs: unknown[] }

export default defineEventHandler(async (event) => {
    const body = await readBody(event)

    const created = await callApi<User>(event, '/api/auth/register', { method: 'POST', body })
    if (created.status !== 201) {
        setResponseStatus(event, created.status)
        return created.data
    }

    // Вход сразу после регистрации: браузер делает один запрос и получает cookie сессии.
    const login = await callApi<User>(event, '/api/auth/login', {
        method: 'POST',
        body: { email: body.email, password: body.password },
    })
    if (login.status !== 201) {
        // Пользователь уже создан, но сессии нет: повторная регистрация даст 409,
        // поэтому просим войти вручную.
        setResponseStatus(event, 502)
        return { detail: 'Учётная запись создана, но войти автоматически не удалось. Войдите с этим email и паролем.' }
    }

    setResponseStatus(event, 201)
    return login.data
})
