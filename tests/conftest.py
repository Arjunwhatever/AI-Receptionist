from datetime import datetime, time, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine, text
from app import booking
from app.db import Base
from app.models import Service, Tenant
import math 
import re 
from app import documents
from app.config import settings 

TEST_URL = "postgresql+psycopg://receptionist:receptionist@localhost:5432/receptionist_test"

@pytest.fixture(scope="session")
def engine():
    engine = create_engine(TEST_URL)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    
@pytest.fixture
def db(engine):
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def tenant(db):
    t = Tenant(
        name="Test Salon",
        timezone="Asia/Kolkata",
        open_time=time(9, 0),
        close_time=time(17, 0),
    )
    db.add(t)
    db.flush()
    return t


@pytest.fixture
def service(db, tenant):
    s = Service(
        tenant_id=tenant.id,
        name="Haircut",
        duration_minutes=60,
        price=500,
    )
    db.add(s)
    db.flush()
    return s
@pytest.fixture
def other_tenant(db):
    t = Tenant(name="Other Salon", timezone="UTC",
               open_time=time(9, 0), close_time=time(17, 0))
    db.add(t)
    db.flush()
    return t


EXTENSION_SQL = "CREATE EXTENSION IF NOT EXISTS btree_gist"
CONSTRAINT_SQL = """
ALTER TABLE appointments
ADD CONSTRAINT no_overlapping_bookings
EXCLUDE USING gist (
    tenant_id WITH =,
    tstzrange(starts_at, ends_at) WITH &&
) WHERE (status = 'booked')
"""
@pytest.fixture(scope="session")
def engine():
    engine = create_engine(TEST_URL)
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text(EXTENSION_SQL))
        conn.execute(text(CONSTRAINT_SQL))
    yield engine
    Base.metadata.drop_all(engine)
    
@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    # "Now" is 1 Nov 2026, before the dates the tests use.
    monkeypatch.setattr(booking, "_now", lambda: datetime(2026, 11, 1, tzinfo=timezone.utc))


@pytest.fixture(scope="session")
def engine():
    engine = create_engine(TEST_URL)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text(EXTENSION_SQL))
        conn.execute(text(CONSTRAINT_SQL))
    yield engine
    Base.metadata.drop_all(engine)


_VOCAB: dict[str, int] = {}


def _fake_embed(texts, kind="document"):
    """Each distinct word gets its own slot, so similarity means shared words."""
    vectors = []
    for text in texts:
        vector = [0.0] * settings.embedding_dim
        for word in re.findall(r"[a-z]+", text.lower()):
            vector[_VOCAB.setdefault(word, len(_VOCAB))] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        vectors.append([x / norm for x in vector])
    return vectors


@pytest.fixture(autouse=True)
def fake_embeddings(monkeypatch):
    monkeypatch.setattr(documents, "embed", _fake_embed)