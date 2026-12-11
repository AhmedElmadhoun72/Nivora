from scripts.schedule_gate import is_due


def test_65_minute_cadence():
    anchor = 30000001
    assert not is_due(anchor, anchor)
    assert not is_due(anchor + 64, anchor)
    assert is_due(anchor + 65, anchor)
    assert is_due(anchor + 69, anchor)
    assert not is_due(anchor + 70, anchor)
    assert is_due(anchor + 130, anchor)
    assert not is_due(anchor + 130, 0)
