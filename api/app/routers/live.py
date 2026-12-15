import json
from collections.abc import AsyncIterable

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from starlette.concurrency import run_in_threadpool

from app.db import SessionLocal
from app.live import hub, seats_snapshot, viewers
from app.models import Event

router = APIRouter(prefix="/api/live", tags=["Реальное время"])


def load_snapshot() -> list[dict]:
    with SessionLocal() as session:
        return seats_snapshot(session)


def existing_event(event_id: int) -> int:
    """Проверка до открытия потока: генератор начинает работу уже после ответа."""
    with SessionLocal() as session:
        if session.get(Event, event_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")
    return event_id


@router.get("/seats", response_class=EventSourceResponse, summary="Поток свободных мест")
async def seats_stream() -> AsyncIterable[ServerSentEvent]:
    subscription = hub.subscribe()
    try:
        snapshot = await run_in_threadpool(load_snapshot)
        yield ServerSentEvent(event="snapshot", data=snapshot, retry=3000)
        while not (subscription.dropped and subscription.queue.empty()):
            payload = await subscription.queue.get()
            yield ServerSentEvent(event="seats", raw_data=payload)
    finally:
        hub.unsubscribe(subscription)


@router.get(
    "/events/{event_id}/viewers",
    response_class=EventSourceResponse,
    summary="Сколько человек сейчас смотрят мероприятие",
)
async def viewers_stream(event_id: int = Depends(existing_event)) -> AsyncIterable[ServerSentEvent]:
    """Счётчик только в памяти процесса: join при подключении, leave при отключении."""
    viewer = viewers.join(event_id)
    try:
        yield ServerSentEvent(
            event="viewers",
            data={"event_id": event_id, "viewers": viewers.count(event_id)},
            retry=3000,
        )
        while not (viewer.dropped and viewer.queue.empty()):
            payload = await viewer.queue.get()
            yield ServerSentEvent(event="viewers", raw_data=payload)
    finally:
        viewers.leave(event_id, viewer)
