import pytest

from app import auth, booking


def test_issued_key_finds_its_tenant(db, tenant):
    key = auth.issue_api_key(db, tenant.id)
    assert key.startswith("rk_")
    assert auth.tenant_for_key(db, key).id == tenant.id


def test_wrong_or_missing_key_finds_nothing(db, tenant):
    auth.issue_api_key(db, tenant.id)
    assert auth.tenant_for_key(db, "rk_wrong") is None
    assert auth.tenant_for_key(db, "") is None
    assert auth.tenant_for_key(db, None) is None


def test_key_is_stored_hashed(db, tenant):
    key = auth.issue_api_key(db, tenant.id)
    assert tenant.api_key_hash != key
    assert key not in tenant.api_key_hash


def test_new_key_replaces_the_old_one(db, tenant):
    old = auth.issue_api_key(db, tenant.id)
    new = auth.issue_api_key(db, tenant.id)
    assert auth.tenant_for_key(db, old) is None
    assert auth.tenant_for_key(db, new) is not None


def test_each_tenant_gets_its_own_key(db, tenant, other_tenant):
    a = auth.issue_api_key(db, tenant.id)
    b = auth.issue_api_key(db, other_tenant.id)
    assert auth.tenant_for_key(db, a).id == tenant.id
    assert auth.tenant_for_key(db, b).id == other_tenant.id


def test_issue_key_for_unknown_business(db):
    with pytest.raises(booking.NotFound):
        auth.issue_api_key(db, 999999)