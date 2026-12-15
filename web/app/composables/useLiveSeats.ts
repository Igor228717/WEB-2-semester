import type { MaybeRefOrGetter } from 'vue'
import type { EventItem, SeatsUpdate } from '~/types/api'

/** Свободные места по мероприятиям из потока. */
export const useLiveSeats = () => useState<Record<number, number>>('live-seats', () => ({}))

/** Статусы мероприятий из потока: опубликовали или отменили — страница узнаёт без перезагрузки. */
export const useLiveStatus = () => useState<Record<number, string>>('live-status', () => ({}))

/** Есть ли соединение с потоком мест. */
export const useLiveConnection = () => useState<boolean>('live-connected', () => false)

/** Мероприятие, которое только что появилось в потоке как опубликованное. */
export const useNewlyPublished = () => useState<SeatsUpdate | null>('live-new-event', () => null)

export function useFreeSeats(event: MaybeRefOrGetter<Pick<EventItem, 'id' | 'free_seats'>>) {
    const live = useLiveSeats()
    return computed(() => {
        const { id, free_seats } = toValue(event)
        return live.value[id] ?? free_seats
    })
}
