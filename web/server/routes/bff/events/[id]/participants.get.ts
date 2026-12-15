type Participant = { user_id: number, full_name: string, email: string, created_at: string }

export default defineEventHandler(async (event) => {
    const answer = await callApi<Participant[]>(event, `/api/events/${idParam(event)}/registrations`)
    if (answer.status !== 200) {
        setResponseStatus(event, answer.status)
        return answer.data
    }
    // Email в браузер не отдаём: на странице он не нужен.
    return answer.data.map(({ user_id, full_name, created_at }) => ({ user_id, full_name, created_at }))
})
