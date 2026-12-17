import hashlib
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.booking import NotFound
from app.models import Tenant


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def issue_api_key(db: Session, tenant_id: int) -> str:
    """Create a new key for a business. The old key stops working."""
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFound("Business not found")
    key = "rk_" + secrets.token_urlsafe(32)
    tenant.api_key_hash = _hash(key)
    db.flush()
    return key


def tenant_for_key(db: Session, key: str | None) -> Tenant | None:
    if not key:
        return None
    return db.execute(
        select(Tenant).where(Tenant.api_key_hash == _hash(key))
    ).scalar_one_or_none()