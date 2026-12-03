"""Rate-limit store: the limit must be the same for every worker on the host."""
from __future__ import annotations

import time

import trustgate.security as security


def test_memory_store_enforces_the_window():
    store = security.RateLimitStore(None)
    assert store.allow("k", 2, 60)[0] is True
    assert store.allow("k", 2, 60)[0] is True
    blocked, retry_after = store.allow("k", 2, 60)
    assert blocked is False
    assert retry_after > 0


def test_sqlite_store_is_shared_between_workers(tmp_path):
    path = str(tmp_path / "rate.db")
    first = security.RateLimitStore(path)
    for _ in range(3):
        assert first.allow("1.2.3.4:/scan", 3, 60)[0] is True
    assert first.allow("1.2.3.4:/scan", 3, 60)[0] is False

    # A second worker (separate connection, same file) must see those hits:
    # this is what makes a multi-worker deployment obey one limit.
    second = security.RateLimitStore(path)
    assert second.allow("1.2.3.4:/scan", 3, 60)[0] is False
    # Another client still has its own budget.
    assert second.allow("5.6.7.8:/scan", 3, 60)[0] is True
    first.close()
    second.close()


def test_sqlite_store_expires_old_hits(tmp_path):
    store = security.RateLimitStore(str(tmp_path / "rate.db"))
    assert store.allow("k", 1, 1)[0] is True
    assert store.allow("k", 1, 1)[0] is False
    time.sleep(1.05)
    assert store.allow("k", 1, 1)[0] is True
    store.close()


def test_forwarded_for_is_ignored_from_an_untrusted_peer(monkeypatch):
    monkeypatch.setattr(security, "TRUSTED_PROXIES", ("10.0.0.1",))
    scope = {
        "client": ("203.0.113.9", 1234),
        "headers": [(b"x-forwarded-for", b"1.1.1.1")],
    }
    # A caller may not choose its own bucket by sending the header.
    assert security.client_ip(scope) == "203.0.113.9"


def test_forwarded_for_is_used_from_a_trusted_proxy(monkeypatch):
    monkeypatch.setattr(security, "TRUSTED_PROXIES", ("10.0.0.1",))
    scope = {
        "client": ("10.0.0.1", 80),
        "headers": [(b"x-forwarded-for", b"198.51.100.7, 10.0.0.1")],
    }
    assert security.client_ip(scope) == "198.51.100.7"


def test_client_ip_without_a_trusted_proxy_configuration(monkeypatch):
    monkeypatch.setattr(security, "TRUSTED_PROXIES", ())
    scope = {
        "client": ("10.0.0.1", 80),
        "headers": [(b"x-forwarded-for", b"198.51.100.7")],
    }
    assert security.client_ip(scope) == "10.0.0.1"


def test_unusable_store_path_falls_back_instead_of_failing(tmp_path):
    # A directory is not a database file: opening it must degrade, not raise.
    store = security.RateLimitStore(str(tmp_path))
    assert store._db is None
    assert store.allow("k", 1, 60)[0] is True
