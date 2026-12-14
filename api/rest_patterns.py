from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import and_
from sqlalchemy.orm import Session

from data.database import get_db
from data.models import LoadPattern, PatternAttribute, PatternAttributeValue, PatternLike, PatternStatus, User
from data.minio_client import upload_file, generate_latin_filename
from api.schemas import (
    PatternResponse, PatternListResponse, PatternPublishRequest,
    LikeRequest, MessageResponse, PatternAttributeChange, PatternAttributeResponse,
)
from api.auth import get_current_user, get_current_user_optional

router = APIRouter(prefix="/api/load_patterns", tags=["load_patterns"])
_attribute_changes_json = TypeAdapter(list[PatternAttributeChange])


def _enrich_pattern(pattern: LoadPattern, db: Session, current_user: Optional[User]) -> dict:
    likes_count = db.query(PatternLike).filter(PatternLike.pattern_id == pattern.id).count()

    is_owner = 0
    is_liked = 0
    if current_user is not None:
        is_owner = 1 if pattern.creator_id == current_user.id else 0
        is_liked = 1 if db.query(PatternLike).filter(
            PatternLike.pattern_id == pattern.id,
            PatternLike.user_id == current_user.id
        ).first() else 0

    return {
        "id": pattern.id,
        "pattern_name": pattern.pattern_name,
        "pattern_code": pattern.pattern_code,
        "status": pattern.status.value,
        "expected_request_count": pattern.expected_request_count,
        "request_count_stddev": pattern.request_count_stddev,
        "average_request_count": pattern.average_request_count,
        "requests_per_second": pattern.requests_per_second,
        "peak_multiplier": pattern.peak_multiplier,
        "duration_hours": pattern.duration_hours,
        "description": pattern.description,
        "use_case": pattern.use_case,
        "image_url": pattern.image_url,
        "video_url": pattern.video_url,
        "base_cpu_cores": pattern.base_cpu_cores,
        "base_ram_gb": pattern.base_ram_gb,
        "created_at": pattern.created_at,
        "published_at": pattern.published_at,
        "creator_id": pattern.creator_id,
        "likes_count": likes_count,
        "is_owner": is_owner,
        "is_liked": is_liked,
    }


# ========== ПУБЛИЧНЫЕ МЕТОДЫ ЧТЕНИЯ (доступны без авторизации) ==========

@router.get(
    "", response_model=PatternListResponse, operation_id="listPatterns",
    summary="Список опубликованных паттернов",
    description="Доступно без авторизации. Если пользователь авторизован - в ответе проставляется is_owner.",
)
def list_patterns(
    max_expected: Optional[int] = Query(None, description="Макс. матожидание (млн)"),
    min_rps: Optional[int] = Query(None, description="Мин. RPS"),
    max_rps: Optional[int] = Query(None, description="Макс. RPS"),
    search: Optional[str] = Query(None, description="Поиск по названию"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    query = db.query(LoadPattern).filter(LoadPattern.status == PatternStatus.published)

    if max_expected is not None:
        query = query.filter(LoadPattern.expected_request_count <= max_expected * 1_000_000)
    if min_rps is not None:
        query = query.filter(LoadPattern.requests_per_second >= min_rps)
    if max_rps is not None:
        query = query.filter(LoadPattern.requests_per_second <= max_rps)
    if search:
        query = query.filter(LoadPattern.pattern_name.ilike(f"%{search}%"))

    patterns = query.order_by(LoadPattern.id).all()
    items = [_enrich_pattern(p, db, current_user) for p in patterns]
    return {"items": items, "total": len(items)}


@router.get(
    "/feed", response_model=PatternResponse, operation_id="readPatternFeed",
    summary="Лента (всегда одна запись)",
    description="Без id возвращает первую запись, с id — выбранную, с id и next=true — следующую.",
)
def feed_patterns(
    id: int | None = Query(None, gt=0, description="ID опубликованного паттерна"),
    next: bool = Query(False, description="Вернуть следующий паттерн после id"),
    current_id: Optional[int] = Query(None, include_in_schema=False),
    another: int = Query(0, ge=0, le=1, include_in_schema=False),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    pattern_id = id if id is not None else (current_id if another == 1 else None)
    next_pattern = next or (id is None and another == 1)
    pattern = _read_published_pattern(db, pattern_id, next_pattern)
    return _enrich_pattern(pattern, db, current_user)


def _read_published_pattern(db: Session, pattern_id: int | None, next_pattern: bool) -> LoadPattern:
    ordered = db.query(LoadPattern).filter(LoadPattern.status == PatternStatus.published).order_by(LoadPattern.id)
    if pattern_id is None:
        pattern = ordered.first()
    elif next_pattern:
        pattern = ordered.filter(LoadPattern.id > pattern_id).first() or ordered.first()
    else:
        pattern = ordered.filter(LoadPattern.id == pattern_id).first()
    if not pattern:
        raise HTTPException(status_code=404, detail="Опубликованный паттерн не найден")
    return pattern


@router.get(
    "/draft", response_model=PatternResponse, operation_id="getPatternDraft",
    summary="Получить свой черновик",
    description="Требуется авторизация - черновик привязан к конкретному пользователю.",
)
def get_draft(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    draft = db.query(LoadPattern).filter(
        LoadPattern.creator_id == current_user.id,
        LoadPattern.status == PatternStatus.draft
    ).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Черновик не найден")
    return _enrich_pattern(draft, db, current_user)


@router.get(
    "/attributes", response_model=list[PatternAttributeResponse], operation_id="listPatternAttributes",
    summary="Получить список атрибутов для нового паттерна",
)
def list_pattern_attributes(db: Session = Depends(get_db)):
    return _attribute_values(db, None)


@router.get(
    "/{pattern_id}", response_model=PatternResponse, operation_id="getPattern",
    include_in_schema=False,
)
def get_pattern(
    pattern_id: int,
    next: bool = Query(default=False, description="Если true - вернуть следующий паттерн"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    pattern = (
        _read_published_pattern(db, pattern_id, next_pattern=True)
        if next else _get_visible_pattern(db, pattern_id, current_user)
    )
    return _enrich_pattern(pattern, db, current_user)


def _get_visible_pattern(db: Session, pattern_id: int, current_user: User | None) -> LoadPattern:
    pattern = db.query(LoadPattern).filter(
        LoadPattern.id == pattern_id,
        LoadPattern.status != PatternStatus.deleted
    ).first()
    if not pattern:
        raise HTTPException(status_code=404, detail="Паттерн не найден")
    if pattern.status == PatternStatus.draft and (current_user is None or pattern.creator_id != current_user.id):
        raise HTTPException(status_code=403, detail="Нет доступа к чужому черновику")
    return pattern


def _attribute_values(db: Session, pattern_id: int | None) -> list[PatternAttributeResponse]:
    rows = db.query(PatternAttribute.id, PatternAttribute.name, PatternAttributeValue.value).outerjoin(
        PatternAttributeValue,
        and_(
            PatternAttributeValue.attribute_id == PatternAttribute.id,
            PatternAttributeValue.pattern_id == pattern_id,
        ),
    ).order_by(PatternAttribute.id).all()
    return [PatternAttributeResponse(attribute_id=id_, name=name, value=value) for id_, name, value in rows]


@router.get(
    "/{pattern_id}/attributes",
    response_model=list[PatternAttributeResponse],
    operation_id="getPatternAttributes",
    summary="Дополнительные атрибуты паттерна",
    description="Каждое определение атрибута возвращается для любого доступного паттерна. У незаполненного атрибута value равно null.",
)
def get_pattern_attributes(
    pattern_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    _get_visible_pattern(db, pattern_id, current_user)
    return _attribute_values(db, pattern_id)


def _resolve_attribute_updates(db: Session, changes: list[PatternAttributeChange]) -> dict[int, str]:
    updates = {change.attribute_id: (change.value or "").strip() for change in changes}
    if len(updates) != len(changes):
        raise HTTPException(status_code=422, detail="Атрибут указан несколько раз")
    if updates:
        known_ids = {id_ for (id_,) in db.query(PatternAttribute.id).filter(PatternAttribute.id.in_(updates)).all()}
        if updates.keys() - known_ids:
            raise HTTPException(status_code=422, detail="Атрибут не найден")
    return updates


def _apply_attribute_updates(db: Session, pattern_id: int, updates: dict[int, str]) -> None:
    if not updates:
        return
    existing = {
        row.attribute_id: row
        for row in db.query(PatternAttributeValue).filter(
            PatternAttributeValue.pattern_id == pattern_id,
            PatternAttributeValue.attribute_id.in_(updates),
        )
    }
    for attribute_id, value in updates.items():
        row = existing.get(attribute_id)
        if not value:
            if row is not None:
                db.delete(row)
        elif row is None:
            db.add(PatternAttributeValue(pattern_id=pattern_id, attribute_id=attribute_id, value=value))
        else:
            row.value = value


@router.patch(
    "/{pattern_id}/attributes",
    response_model=list[PatternAttributeResponse],
    operation_id="updatePatternAttributes",
    summary="Заполнить значения атрибутов своего паттерна",
    description="Передайте ID атрибута из справочника и значение. null или пустая строка очищает значение.",
)
def update_pattern_attributes(
    pattern_id: int,
    changes: list[PatternAttributeChange],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pattern = db.query(LoadPattern).filter(
        LoadPattern.id == pattern_id,
        LoadPattern.status != PatternStatus.deleted,
    ).with_for_update().first()
    if not pattern:
        raise HTTPException(status_code=404, detail="Паттерн не найден")
    if pattern.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец может менять атрибуты паттерна")

    _apply_attribute_updates(db, pattern_id, _resolve_attribute_updates(db, changes))
    db.commit()
    return _attribute_values(db, pattern_id)


# ========== МЕТОДЫ СОЗДАТЕЛЯ (требуют авторизацию) ==========

@router.post(
    "", response_model=PatternResponse, status_code=201, operation_id="createPatternDraft",
    summary="Создать черновик паттерна",
    description="Требуется авторизация. creator_id проставляется автоматически из сессии, с клиента не принимается.",
)
def create_pattern(
    pattern_name: str = Form(...),
    description: Optional[str] = Form(None),
    use_case: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    video: Optional[UploadFile] = File(None),
    attributes: str | None = Form(None, description="JSON-массив значений с attribute_id."),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(User.id).filter(User.id == current_user.id).with_for_update().scalar()
    existing = db.query(LoadPattern).filter(
        LoadPattern.creator_id == current_user.id,
        LoadPattern.status == PatternStatus.draft
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="У вас уже есть черновик. Опубликуйте или удалите его.")
    try:
        changes = _attribute_changes_json.validate_json(attributes) if attributes is not None else []
    except ValidationError as error:
        raise HTTPException(status_code=422, detail="Некорректный список атрибутов") from error
    updates = _resolve_attribute_updates(db, changes)

    image_url = None
    video_url = None

    if image and image.filename:
        img_bytes = image.file.read()
        fname = generate_latin_filename(image.filename)
        image_url = upload_file(img_bytes, fname, image.content_type or "image/jpeg")

    if video and video.filename:
        vid_bytes = video.file.read()
        fname = generate_latin_filename(video.filename)
        video_url = upload_file(vid_bytes, fname, video.content_type or "video/mp4")

    pattern_code = pattern_name.lower().replace(" ", "_").replace("-", "_")
    pattern_code = "".join(c for c in pattern_code if c.isascii())[:50] or "pattern"

    new_pattern = LoadPattern(
        pattern_name=pattern_name,
        pattern_code=pattern_code,
        status=PatternStatus.draft,
        creator_id=current_user.id,
        description=description,
        use_case=use_case,
        image_url=image_url,
        video_url=video_url,
    )
    db.add(new_pattern)
    if updates:
        db.flush()
        db.add_all(
            PatternAttributeValue(pattern_id=new_pattern.id, attribute_id=attribute_id, value=value)
            for attribute_id, value in updates.items() if value
        )
    db.commit()
    db.refresh(new_pattern)
    return _enrich_pattern(new_pattern, db, current_user)


@router.put(
    "/{pattern_id}/publish", response_model=PatternResponse, operation_id="publishPattern",
    summary="Опубликовать черновик (draft -> published)",
    description="Требуется авторизация. Без сессии - 401. Если паттерн чужой - 403.",
)
def publish_pattern(
    pattern_id: int,
    data: PatternPublishRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pattern = db.query(LoadPattern).filter(LoadPattern.id == pattern_id).with_for_update().first()
    if not pattern:
        raise HTTPException(status_code=404, detail="Паттерн не найден")
    if pattern.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец может публиковать")
    if pattern.status != PatternStatus.draft:
        raise HTTPException(status_code=400, detail="Публиковать можно только черновики")
    _apply_attribute_updates(db, pattern_id, _resolve_attribute_updates(db, data.attributes or []))

    if data.pattern_name:
        pattern.pattern_name = data.pattern_name
    pattern.requests_per_second = data.requests_per_second
    pattern.peak_multiplier = data.peak_multiplier
    pattern.duration_hours = data.duration_hours
    pattern.request_count_stddev = data.request_count_stddev
    pattern.description = data.description or pattern.description
    pattern.use_case = data.use_case or pattern.use_case
    pattern.base_cpu_cores = data.base_cpu_cores
    pattern.base_ram_gb = data.base_ram_gb
    pattern.expected_request_count = int(
        data.requests_per_second * data.peak_multiplier * data.duration_hours * 3600
    )
    pattern.average_request_count = data.requests_per_second
    pattern.status = PatternStatus.published
    pattern.published_at = datetime.utcnow()

    db.commit()
    db.refresh(pattern)
    return _enrich_pattern(pattern, db, current_user)


@router.delete(
    "/{pattern_id}", response_model=MessageResponse, operation_id="deletePattern",
    summary="Удалить паттерн (soft delete)",
    description="Требуется авторизация. Удалять можно только свои паттерны.",
)
def delete_pattern(
    pattern_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pattern = db.query(LoadPattern).filter(LoadPattern.id == pattern_id).first()
    if not pattern:
        raise HTTPException(status_code=404, detail="Паттерн не найден")
    if pattern.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Удалять можно только свои паттерны")
    if pattern.status == PatternStatus.deleted:
        raise HTTPException(status_code=400, detail="Паттерн уже удалён")

    pattern.status = PatternStatus.deleted
    db.commit()
    return {"message": f"Паттерн {pattern_id} удалён (soft delete)"}


@router.post(
    "/{pattern_id}/like", response_model=MessageResponse, operation_id="likePattern",
    summary="Поставить/убрать лайк",
    description="Требуется авторизация. value=1 ставит лайк, value=0 убирает.",
)
def like_pattern(
    pattern_id: int,
    data: LikeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pattern = db.query(LoadPattern).filter(
        LoadPattern.id == pattern_id,
        LoadPattern.status == PatternStatus.published
    ).first()
    if not pattern:
        raise HTTPException(status_code=404, detail="Паттерн не найден или не опубликован")

    existing_like = db.query(PatternLike).filter(
        PatternLike.pattern_id == pattern_id,
        PatternLike.user_id == current_user.id
    ).first()

    if data.value == 1:
        if existing_like:
            return {"message": "Лайк уже стоит"}
        db.add(PatternLike(user_id=current_user.id, pattern_id=pattern_id))
        db.commit()
        return {"message": "Лайк поставлен"}
    else:
        if existing_like:
            db.delete(existing_like)
            db.commit()
            return {"message": "Лайк убран"}
        return {"message": "Лайка и не было"}
