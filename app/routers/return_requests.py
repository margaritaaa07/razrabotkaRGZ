import uuid  
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_session
from app.errors import EntityNotFoundError
from app.models import ReturnRequest, ReturnRequestHistory
from app.schemas import (
    ActionRequest,
    HistoryOut,
    ListOut,
    ReturnRequestCreate,
    ReturnRequestOut,
)
from app.states import get_state

router = APIRouter(prefix="/api/v1/return-requests", tags=["return-requests"])


def _get_entity(session: Session, req_id: UUID, lock: bool = False) -> ReturnRequest:
    stmt = select(ReturnRequest).where(ReturnRequest.id == req_id)
    if lock:
        stmt = stmt.with_for_update()
    entity = session.execute(stmt).scalar_one_or_none()
    if not entity:
        raise EntityNotFoundError("Заявка не найдена")
    return entity


@router.post("", response_model=ReturnRequestOut, status_code=201)
def create_request(
    payload: ReturnRequestCreate,
    session: Session = Depends(get_session),
):
    number = f"RET-{int(datetime.now().timestamp())}-{str(uuid.uuid4())[:4]}"
    
    entity = ReturnRequest(**payload.model_dump(), number=number, status="created")
    session.add(entity)
    session.flush()
    session.add(ReturnRequestHistory(
        request_id=entity.id,
        action="create",
        from_status=None,
        to_status="created",
        actor_role="customer",
        actor=payload.customer_name,
        comment="Заявка создана",
    ))
    session.commit()
    session.refresh(entity)
    return entity


@router.get("", response_model=ListOut)
def list_requests(
    status: list[str] | None = Query(default=None),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    customer_name: str | None = Query(default=None),
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
):
    conditions = []
    if status:
        conditions.append(ReturnRequest.status.in_(status))
    if created_from:
        conditions.append(ReturnRequest.created_at >= created_from)
    if created_to:
        conditions.append(ReturnRequest.created_at <= created_to)
    if customer_name:
        conditions.append(ReturnRequest.customer_name == customer_name)

    stmt = (
        select(ReturnRequest)
        .where(*conditions)
        .order_by(ReturnRequest.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    count_stmt = select(func.count()).select_from(ReturnRequest).where(*conditions)

    items = session.execute(stmt).scalars().all()
    total = session.execute(count_stmt).scalar_one()
    return ListOut(items=items, total=total)


@router.get("/{req_id}", response_model=ReturnRequestOut)
def get_request(req_id: UUID, session: Session = Depends(get_session)):
    return _get_entity(session, req_id)


@router.get("/{req_id}/actions")
def list_actions(
    req_id: UUID,
    session: Session = Depends(get_session),
    x_role: str = Header(..., alias="X-Role"),
):
    entity = _get_entity(session, req_id)
    state = get_state(entity.status)
    return {"actions": state.list_actions(x_role)}


@router.post("/{req_id}/actions/{action_code}", response_model=ReturnRequestOut)
def perform_action(
    req_id: UUID,
    action_code: str,
    payload: ActionRequest | None = Body(default=None),
    session: Session = Depends(get_session),
    x_role: str = Header(..., alias="X-Role"),
    x_actor: str = Header(..., alias="X-Actor"),
):
    body = (payload or ActionRequest()).model_dump(exclude_unset=True)

    entity = _get_entity(session, req_id, lock=True)
    state = get_state(entity.status)
    action = state.get_action(action_code, x_role, entity, body)

    from_status = entity.status

    for k, v in body.items():
        if k != "comment" and v is not None and hasattr(entity, k):
            setattr(entity, k, v)

    if action.effect:
        action.effect(entity, body)
    elif action.target_status:
        entity.status = action.target_status

    entity.updated_at = datetime.now(UTC)

    session.add(ReturnRequestHistory(
        request_id=entity.id,
        action=action.code,
        from_status=from_status,
        to_status=entity.status,
        actor_role=x_role,
        actor=x_actor,
        comment=body.get("comment"),
    ))
    session.commit()
    session.refresh(entity)
    return entity


@router.get("/{req_id}/history", response_model=list[HistoryOut])
def get_history(req_id: UUID, session: Session = Depends(get_session)):
    _get_entity(session, req_id)
    stmt = (
        select(ReturnRequestHistory)
        .where(ReturnRequestHistory.request_id == req_id)
        .order_by(ReturnRequestHistory.occurred_at)
    )
    return session.execute(stmt).scalars().all()