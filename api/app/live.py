import asyncio
import json
import logging
import threading
import time
from dataclasses import dataclass, field

import psycopg
from sqlalchemy import select, func, make_url
from sqlalchemy.orm import Session

from app.db import DATABASE_URL
from app.models import FREE_SEATS, Event

CHANNEL = "seats"
logger= logging.getLogger("app.live")

LISTEN_DSN = make_url(DATABASE_URL).set(drivername="postgresql").render_as_string(hide_password=False)

def seats_snapshot(session: Session) -> list[dict]:
    rows = session.execute(
        select(Event.id, FREE_SEATS).where(Event.status == "published", Event.starts_at > func.now())
    ).all()
    return [{"event_id": event_id, "free_seats": free, "status": "published"} for event_id, free in rows]

@dataclass(eq=False)
class Subscription:
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    dropped: bool = False


class SeatsHub:

    def __init__(self) -> None:
        self._subscriptions: set[Subscription] = set()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def size(self) -> int:
        return len(self._subscriptions)

    def subscribe(self) -> Subscription:
        subscription = Subscription()
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def publish(self, payload: str) -> None:
        for subscription in list(self._subscriptions):
            try:
                subscription.queue.put_nowait(payload)
            except asyncio.QueueFull:
                subscription.dropped = True
                self._subscriptions.discard(subscription)

    def listen(self) -> None:
        """Одно соединение LISTEN на весь процесс — в отдельном потоке.

        psycopg в async-режиме не работает с ProactorEventLoop (умолчание
        uvicorn на Windows), поэтому слушаем синхронным соединением и
        складываем сообщения в loop основного потока.
        """
        if self._thread is not None:
            return
        loop = asyncio.get_running_loop()
        self._thread = threading.Thread(target=self._listen, args=(loop,), name="seats-listener", daemon=True)
        self._thread.start()

    def _listen(self, loop: asyncio.AbstractEventLoop) -> None:
        while not self._stop.is_set():
            try:
                with psycopg.connect(LISTEN_DSN, autocommit=True) as conn:
                    conn.execute(f"LISTEN {CHANNEL}")
                    logger.info("live: слушаю канал %s", CHANNEL)
                    for notify in conn.notifies(timeout=0.5):
                        loop.call_soon_threadsafe(self.publish, notify.payload)
            except Exception as exc:  # noqa: BLE001 — слушатель не должен умирать молча
                logger.warning("live: слушатель упал (%s), повтор через 2 с", exc)
                time.sleep(2)

    def stop(self) -> None:
        self._stop.set()
        self._thread = None


@dataclass(eq=False)
class Viewer:
    """Одна вкладка, которая сейчас смотрит мероприятие."""
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=10))
    dropped: bool = False


class ViewersHub:
    """Счётчик зрителей одного мероприятия: только в памяти процесса."""

    def __init__(self) -> None:
        self._rooms: dict[int, set[Viewer]] = {}

    def count(self, event_id: int) -> int:
        return len(self._rooms.get(event_id, ()))

    def join(self, event_id: int) -> Viewer:
        viewer = Viewer()
        self._rooms.setdefault(event_id, set()).add(viewer)
        self._broadcast(event_id, exclude=viewer)
        return viewer

    def leave(self, event_id: int, viewer: Viewer) -> None:
        room = self._rooms.get(event_id)
        if room is None:
            return
        room.discard(viewer)
        if not room:
            self._rooms.pop(event_id, None)
        self._broadcast(event_id)

    def _broadcast(self, event_id: int, exclude: Viewer | None = None) -> None:
        payload = json.dumps({"event_id": event_id, "viewers": self.count(event_id)})
        for viewer in list(self._rooms.get(event_id, ())):
            if viewer is exclude:
                continue
            try:
                viewer.queue.put_nowait(payload)
            except asyncio.QueueFull:
                viewer.dropped = True
                self._rooms[event_id].discard(viewer)


hub = SeatsHub()
viewers = ViewersHub()
