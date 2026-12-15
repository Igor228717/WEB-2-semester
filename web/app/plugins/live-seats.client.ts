import type { SeatsUpdate } from '~/types/api'

// Скрытую вкладку держим подключённой не дольше минуты: браузер продолжает
// держать SSE-поток и у скрытой страницы, а нам нужен честный счётчик.
const HIDDEN_LIMIT_MS = 60_000

export default defineNuxtPlugin(() => {
    const seats = useLiveSeats()
    const statuses = useLiveStatus()
    const connected = useLiveConnection()
    const newlyPublished = useNewlyPublished()

    let source: EventSource | null = null
    let hiddenTimer: ReturnType<typeof setTimeout> | undefined
    // id опубликованных мероприятий из последнего снимка: всё, чего в нём нет,
    // но что пришло в потоке со статусом published, — только что опубликовали.
    let knownIds: Set<number> | null = null

    function apply(update: SeatsUpdate) {
        seats.value[update.event_id] = update.free_seats
        if (update.status) {
            statuses.value[update.event_id] = update.status
        }
        if (update.status === 'published') {
            if (knownIds && !knownIds.has(update.event_id)) {
                knownIds.add(update.event_id)
                newlyPublished.value = update
            }
        }
        else if (update.status) {
            knownIds?.delete(update.event_id)
        }
    }

    function open() {
        if (source) return
        const stream = new EventSource('/api/live/seats')
        source = stream

        stream.addEventListener('open', () => {
            connected.value = true
        })
        // EventSource переподключается сам; пока не открылся — считаем, что связи нет.
        stream.addEventListener('error', () => {
            connected.value = false
            // readyState === CLOSED значит, что браузер переподключаться не будет
            // (например, сервер ответил не 200). Тогда пробуем сами.
            if (stream.readyState === EventSource.CLOSED && source === stream) {
                source = null
                setTimeout(() => {
                    if (!source && document.visibilityState !== 'hidden') open()
                }, 3000)
            }
        })
        stream.addEventListener('snapshot', (message) => {
            const items: SeatsUpdate[] = JSON.parse((message as MessageEvent).data)
            const ids = new Set(items.map(item => item.event_id))
            if (knownIds) {
                for (const item of items) {
                    if (item.status === 'published' && !knownIds.has(item.event_id)) {
                        newlyPublished.value = item
                        break
                    }
                }
            }
            knownIds = ids
            seats.value = Object.fromEntries(items.map(item => [item.event_id, item.free_seats]))
        })
        stream.addEventListener('seats', (message) => {
            apply(JSON.parse((message as MessageEvent).data) as SeatsUpdate)
        })
    }

    function close() {
        source?.close()
        source = null
        connected.value = false
    }

    function onVisibilityChange() {
        if (document.visibilityState === 'hidden') {
            clearTimeout(hiddenTimer)
            hiddenTimer = setTimeout(close, HIDDEN_LIMIT_MS)
            return
        }
        clearTimeout(hiddenTimer)
        if (!source) open()
    }

    onNuxtReady(() => {
        open()
        document.addEventListener('visibilitychange', onVisibilityChange)
    })
})
