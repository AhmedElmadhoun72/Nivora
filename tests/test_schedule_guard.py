import json
from types import SimpleNamespace
from scripts import schedule_guard as gate


def test_due_respects_five_minutes_and_manual():
    assert not gate.is_due(1299, 1000)
    assert gate.is_due(1300, 1000)
    assert gate.is_due(1001, 1000, manual=True)


def test_latest_reservation_ignores_other_keys():
    caches = [{'key': 'sendauto-delivery-v1-1500-1-1'}, {'key': 'sendauto-delivery-v1-2000-2-1'}, {'key': 'unrelated'}]
    assert gate.latest_timestamp(caches, 1000) == 2000
    assert gate.latest_timestamp([], 1000) == 1000


def test_verify_requires_exact_key_and_ref(monkeypatch):
    key = 'sendauto-delivery-v1-1234-1-1'
    monkeypatch.setattr(gate, 'get_caches', lambda repo, ref, key: [{'key': key, 'ref': 'refs/heads/main'}])
    assert gate.verify_reservation('o/r', 'refs/heads/main', key)
    assert not gate.verify_reservation('o/r', 'refs/heads/other', key)


def test_api_failure_does_not_fall_back_to_sending(monkeypatch):
    import pytest
    monkeypatch.setattr(gate.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout=''))
    with pytest.raises(RuntimeError):
        gate.get_caches('o/r', 'refs/heads/main')
