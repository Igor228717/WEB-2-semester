from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db import SessionDep, violated_constraint
from app.models import Event, Registration, User
from app.schemas import ErrorResponse, RegistrationRead

router = APIRouter(prefix="/api/events/{event_id}/registrations", tags=["Записи"])

# Пути временные: входа в систему пока нет, пользователя передаём в адресе.
# Когда появится вход (практика 5), путь станет /registrations/me.

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Мероприятия или пользователя нет"}}
CONFLICT = {
    409: {
        "model": ErrorResponse,
        "description": "Нет мест, уже записан, запись закрыта или мероприятие началось (BR-2…BR-5)",
    }
}


def get_event_or_404(session, event_id: int, lock: bool = False) -> Event:
    event = session.get(Event, event_id, with_for_update=lock)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Мероприятие не найдено")
    return event


@router.post(
    "/{user_id}",
    response_model=RegistrationRead,
    status_code=status.HTTP_201_CREATED,
    responses={**NOT_FOUND, **CONFLICT},
    summary="Записать пользователя на мероприятие",
)
def register(event_id: int, user_id: int, session: SessionDep):
    """Записывает пользователя, если есть места и запись ещё открыта.

    Строка мероприятия блокируется (`FOR UPDATE`): два одновременных запроса
    не могут оба увидеть одно последнее место (BR-3).
    """
    event = get_event_or_404(session, event_id, lock=True)
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")

    if event.status != "published":
        raise HTTPException(status.HTTP_409_CONFLICT, "Запись открыта только на опубликованные мероприятия")
    if event.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT, "Мероприятие уже началось")

    active = select(func.count()).select_from(Registration).where(
        Registration.event_id == event_id, Registration.status == "active"
    )
    if session.scalar(active.where(Registration.user_id == user_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Пользователь уже записан на это мероприятие")
    if session.scalar(active) >= event.capacity:
        raise HTTPException(status.HTTP_409_CONFLICT, "Свободных мест нет")

    registration = Registration(event_id=event_id, user_id=user_id)
    session.add(registration)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if violated_constraint(exc) == "registrations_one_active":
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Пользователь уже записан на это мероприятие"
            ) from exc
        raise
    return registration


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse, "description": "Мероприятия нет или активной записи нет"},
        409: {"model": ErrorResponse, "description": "Мероприятие уже началось (BR-5)"},
    },
    summary="Отменить запись пользователя",
)
def cancel(event_id: int, user_id: int, session: SessionDep):
    """BR-5: отменить запись можно до начала мероприятия, место освобождается сразу.

    Строка записи **не удаляется**: у неё меняется статус на `cancelled`. Поэтому
    частичный уникальный индекс `registrations_one_active` перестаёт её учитывать,
    и пользователь может записаться снова.
    """
    event = get_event_or_404(session, event_id)
    registration = session.scalars(
        select(Registration).where(
            Registration.event_id == event_id,
            Registration.user_id == user_id,
            Registration.status == "active",
        )
    ).first()
    if registration is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Активной записи нет")
    if event.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Мероприятие уже началось — отменить запись нельзя"
        )
    registration.status = "cancelled"
    session.commit()
