from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.booking import NotFound
from app.models import Call, CallTurn, Tenant


def start_call(db: Session, tenant_id: int, channel: str = "text") -> Call:
    if db.get(Tenant, tenant_id) is None:
        raise NotFound("Business not found")
    call = Call(tenant_id=tenant_id, channel=channel)
    db.add(call)
    db.flush()
    return call


def _get_call(db: Session, tenant_id: int, call_id: int) -> Call:
    call = db.execute(
        select(Call).where(Call.id == call_id, Call.tenant_id == tenant_id)
    ).scalar_one_or_none()
    if call is None:
        raise NotFound("Call not found")
    return call


def add_turn(db: Session, tenant_id: int, call_id: int, role: str, content: str,
             tool_name: str | None = None, latency_ms: int | None = None) -> CallTurn:
    _get_call(db, tenant_id, call_id)

    next_seq = db.execute(
        select(func.coalesce(func.max(CallTurn.seq), 0) + 1)
        .where(CallTurn.call_id == call_id)
    ).scalar_one()

    turn = CallTurn(call_id=call_id, seq=next_seq, role=role, content=content,
                    tool_name=tool_name, latency_ms=latency_ms)
    db.add(turn)
    db.flush()
    return turn


def get_transcript(db: Session, tenant_id: int, call_id: int) -> list[CallTurn]:
    _get_call(db, tenant_id, call_id)
    query = (
        select(CallTurn)
        .where(CallTurn.call_id == call_id)
        .order_by(CallTurn.seq)
    )
    return list(db.execute(query).scalars())


def end_call(db: Session, tenant_id: int, call_id: int) -> Call:
    call = _get_call(db, tenant_id, call_id)
    if call.ended_at is None:
        call.ended_at = datetime.now(timezone.utc)
        db.flush()
    return call