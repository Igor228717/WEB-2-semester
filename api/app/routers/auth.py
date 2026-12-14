import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, status, HTTPException, Response, Request
from sqlalchemy import select, func, delete
from sqlalchemy.exc import IntegrityError

from app.auth import CurrentUser
from app.schemas import (
    ErrorResponse,
    UserRead,
    RegisterRequest,
    LoginRequest,
    PasswordChange,
)
from app.db import SessionDep, violated_constraint
from app.models import User, AuthSession, LoginAttempt
from app.security import (
    hash_password,
    verify_password,
    new_session_token,
    token_digest,
    SESSION_TTL, SESSION_COOKIE, COOKIE_SECURE
)

router = APIRouter(prefix="/api/auth", tags=["Вход"])

UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Не выполнен вход"}}

# BR-8: не больше 5 неудачных попыток входа на один email за 15 минут.
LOGIN_LIMIT = 5
LOGIN_WINDOW = timedelta(minutes=15)


def _recent_attempts(session, email: str, now: datetime) -> list[LoginAttempt]:
    return list(
        session.scalars(
            select(LoginAttempt)
            .where(
                LoginAttempt.email == email,
                LoginAttempt.created_at > now - LOGIN_WINDOW,
            )
            .order_by(LoginAttempt.created_at)
        )
    )


def _minutes_word(minutes: int) -> str:
    if minutes % 10 == 1 and minutes % 100 != 11:
        return "минуту"
    if 2 <= minutes % 10 <= 4 and not 12 <= minutes % 100 <= 14:
        return "минуты"
    return "минут"


def _check_login_limit(session, email: str) -> None:
    """429, если за последние 15 минут было 5 и больше неудачных попыток.

    Проверяется до сверки пароля: при шестой попытке ответ не должен зависеть
    от того, угадан пароль или нет.
    """
    now = datetime.now(timezone.utc)
    attempts = _recent_attempts(session, email, now)
    if len(attempts) < LOGIN_LIMIT:
        return
    # Ждём, пока из окна выйдет столько старых попыток, чтобы осталось 4.
    unlocks_at = attempts[len(attempts) - LOGIN_LIMIT].created_at + LOGIN_WINDOW
    minutes = max(1, math.ceil((unlocks_at - now).total_seconds() / 60))
    raise HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Слишком много попыток, попробуйте через {minutes} {_minutes_word(minutes)}",
    )


def _record_failure(session, email: str) -> None:
    session.add(LoginAttempt(email=email))
    session.commit()


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse, "description": "Email уже зарегистрирован"}},
    summary="Регистрация студента",
)
def register(payload: RegisterRequest, session: SessionDep):
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if violated_constraint(exc) == "users_email_key":
            raise HTTPException(status.HTTP_409_CONFLICT, "Этот email уже зарегистрирован") from exc
        raise
    return user


@router.post(
    "/login",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        **UNAUTHORIZED,
        429: {"model": ErrorResponse, "description": "Слишком много неудачных попыток за 15 минут"},
    },
    summary="Вход",
)
def login(payload: LoginRequest, response: Response, session: SessionDep):
    email = payload.email.strip().lower()
    _check_login_limit(session, email)

    user = session.scalars(select(User).where(func.lower(User.email) == email)).first()
    if not verify_password(user.password_hash if user else None, payload.password):
        _record_failure(session, email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    if not user.is_active:
        _record_failure(session, email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")

    token = new_session_token()
    session.add(
        AuthSession(
            token_hash=token_digest(token),
            user=user,
            expires_at=datetime.now(timezone.utc) + SESSION_TTL,
        )
    )
    session.commit()

    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax"
    )

    return user


@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        **UNAUTHORIZED,
        400: {"model": ErrorResponse, "description": "Старый пароль неверен"},
    },
    summary="Смена пароля",
)
def change_password(
    payload: PasswordChange, request: Request, user: CurrentUser, session: SessionDep
):
    """Меняет пароль и завершает все остальные сессии пользователя.

    Если старый пароль неверен — 400. Слишком короткий новый пароль отсекает
    схема (422). Текущая сессия остаётся рабочей: cookie в этом запросе
    выписывать заново не нужно.
    """
    if not verify_password(user.password_hash, payload.old_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Старый пароль неверен")

    user.password_hash = hash_password(payload.new_password)
    current_token = request.cookies.get(SESSION_COOKIE, "")
    session.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user.id,
            AuthSession.token_hash != token_digest(current_token),
        )
    )
    session.commit()


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=UNAUTHORIZED,
    summary="Выход"
)
def logout(request: Request, response: Response, user: CurrentUser, session: SessionDep):
    token = request.cookies.get(SESSION_COOKIE, "")
    session.execute(delete(AuthSession).where(AuthSession.token_hash == token_digest(token)))
    session.commit()
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=COOKIE_SECURE, samesite="lax")


@router.get("/me", response_model=UserRead, responses=UNAUTHORIZED, summary="Кто я")
def me(user: CurrentUser):
    return user
