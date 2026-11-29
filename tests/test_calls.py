import pytest

from app import booking, calls


def test_turns_get_increasing_seq(db, tenant):
    call = calls.start_call(db, tenant.id)
    a = calls.add_turn(db, tenant.id, call.id, "user", "hi")
    b = calls.add_turn(db, tenant.id, call.id, "assistant", "hello", latency_ms=800)
    assert (a.seq, b.seq) == (1, 2)
    assert b.latency_ms == 800


def test_transcript_is_in_order(db, tenant):
    call = calls.start_call(db, tenant.id)
    for role, text in [("user", "hi"), ("assistant", "hello"), ("user", "bye")]:
        calls.add_turn(db, tenant.id, call.id, role, text)
    turns = calls.get_transcript(db, tenant.id, call.id)
    assert [t.content for t in turns] == ["hi", "hello", "bye"]


def test_other_tenant_cannot_read_or_write(db, tenant, other_tenant):
    call = calls.start_call(db, tenant.id)
    with pytest.raises(booking.NotFound):
        calls.get_transcript(db, other_tenant.id, call.id)
    with pytest.raises(booking.NotFound):
        calls.add_turn(db, other_tenant.id, call.id, "user", "sneaky")


def test_end_call_sets_ended_at(db, tenant):
    call = calls.start_call(db, tenant.id)
    assert call.ended_at is None
    ended = calls.end_call(db, tenant.id, call.id)
    assert ended.ended_at is not None