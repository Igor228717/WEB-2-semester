import type { MaybeRefOrGetter } from 'vue'
import type { ViewersUpdate } from '~/types/api'

const HIDDEN_LIMIT_MS = 60_000

/** Счётчик «сейчас смотрят» для страницы мероприятия. */
export function useLiveViewers(eventId: MaybeRefOrGetter<number | string>) {
    const viewers = ref<number | null>(null)
    let source: EventSource | null = null
    let hiddenTimer: ReturnType<typeof setTimeout> | undefined

    function open() {
        if (source) return
        const stream = new EventSource(`/api/live/events/${toValue(eventId)}/viewers`)
        source = stream
        stream.addEventListener('viewers', (message) => {
            const update = JSON.parse((message as MessageEvent).data) as ViewersUpdate
            viewers.value = update.viewers
        })
        // При обрыве EventSource переподключится сам — число придёт новым событием.
        stream.addEventListener('error', () => {
            viewers.value = null
        })
    }

    function close() {
        source?.close()
        source = null
        viewers.value = null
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

    onMounted(() => {
        open()
        document.addEventListener('visibilitychange', onVisibilityChange)
    })

    onBeforeUnmount(() => {
        clearTimeout(hiddenTimer)
        document.removeEventListener('visibilitychange', onVisibilityChange)
        close()
    })

    return { viewers }
}
