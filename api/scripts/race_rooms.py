"""Гонка за аудиторию: три запроса одновременно создают мероприятия в одной комнате.

Запуск (API уже поднят, демо-данные загружены):

    python -m scripts.race_rooms              # из каталога api
    python scripts/race_rooms.py --base-url http://localhost:8000

Скрипт отправляет три POST /api/events с одинаковыми аудиторией и временем.
Ожидаемо: создаётся одно мероприятие (201), остальные получают 409 с одним из
двух текстов. Запускайте несколько раз: какой из текстов попадётся — зависит от
того, успел ли второй запрос пройти проверку `check_business_rules` до коммита
первого.
"""
import argparse
import json
import threading
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, time, timedelta, timezone

TOMSK = timezone(timedelta(hours=7))

results: list[tuple[int, int, str]] = []
lock = threading.Lock()


def create_event(base_url: str, payload: dict, barrier: threading.Barrier, index: int) -> None:
    barrier.wait()  # три запроса уходят максимально близко друг к другу
    request = urllib.request.Request(
        f"{base_url}/api/events",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status, body = response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        status, body = exc.code, json.loads(exc.read() or b"{}")
    detail = body.get("detail")
    if not isinstance(detail, str):
        detail = json.dumps(detail, ensure_ascii=False)
    with lock:
        results.append((index, status, detail))


def main() -> None:
    parser = argparse.ArgumentParser(description="Три одновременных создания мероприятия в одной аудитории")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--club-id", type=int, default=1)
    parser.add_argument("--room-id", type=int, default=1)
    parser.add_argument("--capacity", type=int, default=10)
    parser.add_argument("--days-ahead", type=int, default=30, help="через сколько дней от сегодня")
    args = parser.parse_args()

    starts_at = datetime.combine(
        datetime.now(TOMSK).date() + timedelta(days=args.days_ahead), time(10, 0), TOMSK
    )
    ends_at = starts_at + timedelta(hours=2)

    barrier = threading.Barrier(3)
    threads = [
        threading.Thread(
            target=create_event,
            args=(
                args.base_url,
                {
                    "title": f"Гонка за аудиторию #{index}",
                    "description": "Создано скриптом race_rooms.py",
                    "club_id": args.club_id,
                    "room_id": args.room_id,
                    "starts_at": starts_at.isoformat(),
                    "ends_at": ends_at.isoformat(),
                    "capacity": args.capacity,
                },
                barrier,
                index,
            ),
        )
        for index in (1, 2, 3)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    print(f"Аудитория {args.room_id}, {starts_at:%d.%m %H:%M}–{ends_at:%H:%M} ({starts_at:%z})")
    for index, status, detail in sorted(results):
        print(f"  запрос {index}: {status} — {detail}")

    codes = Counter(status for _, status, _ in results)
    print("Итого кодов:", dict(sorted(codes.items())))
    created = codes.get(201, 0)
    print(f"Создано мероприятий: {created}")
    if created > 1:
        print("ВНИМАНИЕ: ограничение events_room_no_overlap не сработало")


if __name__ == "__main__":
    main()
