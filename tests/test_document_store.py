import pytest
from sqlalchemy import select

from app import booking, documents
from app.models import DocumentChunk

INFO = (
    "Haircut costs 500 rupees. Beard trim costs 250 rupees.\n\n"
    "We are open Monday to Saturday from 9 AM to 5 PM.\n\n"
    "Free parking is behind the building."
)


def test_add_document_stores_one_row_per_chunk(db, tenant):
    doc = documents.add_document(db, tenant.id, "info.txt", INFO, max_chars=80)
    rows = db.execute(
        select(DocumentChunk).where(DocumentChunk.document_id == doc.id)
    ).scalars().all()
    assert len(rows) == 3
    assert sorted(r.chunk_index for r in rows) == [0, 1, 2]


def test_empty_document_rejected(db, tenant):
    with pytest.raises(booking.InvalidDetails):
        documents.add_document(db, tenant.id, "empty.txt", "  \n\n ")


def test_document_for_unknown_business_rejected(db):
    with pytest.raises(booking.NotFound):
        documents.add_document(db, 999999, "info.txt", INFO)


def test_search_finds_opening_hours(db, tenant):
    documents.add_document(db, tenant.id, "info.txt", INFO, max_chars=80)
    hits = documents.search(db, tenant.id, "what time are you open?")
    assert "Monday to Saturday" in hits[0].content
    assert hits[0].filename == "info.txt"


def test_search_finds_prices(db, tenant):
    documents.add_document(db, tenant.id, "info.txt", INFO, max_chars=80)
    hits = documents.search(db, tenant.id, "how much does a haircut cost")
    assert "Haircut" in hits[0].content


def test_search_respects_limit(db, tenant):
    documents.add_document(db, tenant.id, "info.txt", INFO, max_chars=80)
    assert len(documents.search(db, tenant.id, "parking", limit=1)) == 1


def test_unrelated_question_is_filtered_out(db, tenant):
    documents.add_document(db, tenant.id, "info.txt", INFO, max_chars=80)
    assert documents.search(db, tenant.id, "zebra giraffe", min_score=0.1) == []


def test_search_is_scoped_to_the_tenant(db, tenant, other_tenant):
    documents.add_document(db, tenant.id, "info.txt", INFO)
    assert documents.search(db, other_tenant.id, "what time are you open?") == []


def test_delete_document_removes_its_chunks(db, tenant):
    doc = documents.add_document(db, tenant.id, "info.txt", INFO)
    documents.delete_document(db, tenant.id, doc.id)
    assert documents.search(db, tenant.id, "parking") == []


def test_delete_other_tenants_document_raises(db, tenant, other_tenant):
    doc = documents.add_document(db, tenant.id, "info.txt", INFO)
    with pytest.raises(booking.NotFound):
        documents.delete_document(db, other_tenant.id, doc.id)