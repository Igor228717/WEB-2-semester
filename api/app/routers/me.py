from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import contains_eager

from app.auth import CurrentUser
from app.db import SessionDep
from app.models import Event, Registration
from app.schemas import ErrorResponse, MyRegistration

router = APIRouter(prefix="/api/me", tags=["Мои записи"])

UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Не выполнен вход"}}


@router.get(
    "/registrations",
    response_model=list[MyRegistration],
    responses=UNAUTHORIZED,
    summary="Мои активные записи",
)
def my_registrations(user: CurrentUser, session: SessionDep):
    """Активные записи текущего пользователя по времени начала.

    Один запрос: запись, мероприятие и аудитория соединяются `JOIN`-ами,
    поэтому число запросов не зависит от количества записей.
    """
    registrations = session.scalars(
        select(Registration)
        .join(Registration.event)
        .where(Registration.user_id == user.id, Registration.status == "active")
        .options(contains_eager(Registration.event).joinedload(Event.room))
        .order_by(Event.starts_at)
    ).all()
    return [
        MyRegistration(
            registration_id=registration.id,
            event_id=registration.event_id,
            title=registration.event.title,
            starts_at=registration.event.starts_at,
            room=registration.event.room.name,
        )
        for registration in registrations
    ]
