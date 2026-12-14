from fastapi import APIRouter, HTTPException, status

from app import storage
from app.schemas import Club, ClubCreate, ClubUpdate, ErrorResponse, Room

router = APIRouter(prefix="/api", tags=["Справочники"])

CLUB_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Клуба с таким id нет"}}
CLUB_NAME_TAKEN = {
    409: {
        "model": ErrorResponse,
        "description": "Клуб с таким названием уже есть (без учёта регистра)",
    }
}
CLUB_HAS_EVENTS = {
    409: {
        "model": ErrorResponse,
        "description": "У клуба есть мероприятия — сначала перенесите или удалите их",
    }
}


@router.get("/clubs", response_model=list[Club], summary="Клубы")
def list_clubs():
    """Все клубы по возрастанию id."""
    return list(storage.CLUBS.values())


@router.get(
    "/clubs/{club_id}",
    response_model=Club,
    responses={404: {"model": ErrorResponse, "description": "Клуб не найден"}},
    summary="Один клуб",
)
def get_club(club_id: int):
    """Клуб по id. Не число в пути — 422, нет такого клуба — 404."""
    club = storage.CLUBS.get(club_id)
    if club is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Клуб не найден")
    return club


@router.post(
    "/clubs",
    response_model=Club,
    status_code=status.HTTP_201_CREATED,
    responses=CLUB_NAME_TAKEN,
    summary="Создать клуб",
)
def create_club(payload: ClubCreate):
    """Создаёт клуб.

    Название обрезается по краям и сравнивается с существующими без учёта регистра:
    «it-клуб», «IT-клуб » и «IT-КЛУБ» — один и тот же клуб, второй запрос получит 409.
    """
    if storage.club_by_name(payload.name) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Клуб «{payload.name.strip()}» уже существует",
        )
    club = {"id": storage.next_club_id(), "name": payload.name.strip()}
    storage.CLUBS[club["id"]] = club
    return club


@router.patch(
    "/clubs/{club_id}",
    response_model=Club,
    responses={**CLUB_NOT_FOUND, **CLUB_NAME_TAKEN},
    summary="Переименовать клуб",
)
def rename_club(club_id: int, payload: ClubUpdate):
    """Меняет название клуба.

    Правила те же, что при создании: 2–100 символов, пробелы обрезаются,
    занятое название — 409. Переименование в своё же название (в другом регистре)
    конфликтом не считается.
    """
    club = storage.CLUBS.get(club_id)
    if club is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Клуб не найден")
    namesake = storage.club_by_name(payload.name)
    if namesake is not None and namesake["id"] != club_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Клуб «{payload.name.strip()}» уже существует",
        )
    club["name"] = payload.name.strip()
    return club


@router.delete(
    "/clubs/{club_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**CLUB_NOT_FOUND, **CLUB_HAS_EVENTS},
    summary="Удалить клуб",
)
def delete_club(club_id: int):
    """Удаляет клуб, у которого нет мероприятий.

    Если мероприятия есть — 409, и в `detail` сказано, сколько их:
    удалять их каскадом вместе с клубом нельзя, афиша потеряет данные.
    """
    club = storage.CLUBS.get(club_id)
    if club is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Клуб не найден")
    events = [event for event in storage.EVENTS.values() if event["club_id"] == club_id]
    if events:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"У клуба «{club['name']}» {len(events)} мероприятий — удалите их или перенесите в другой клуб",
        )
    del storage.CLUBS[club_id]


@router.get("/rooms", response_model=list[Room], summary="Аудитории")
def list_rooms():
    """Аудитории: id, название, корпус и вместимость."""
    return list(storage.ROOMS.values())
