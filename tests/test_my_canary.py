"""Unit tests cho Bonus B1 — StickyRouter (src/lab/canary.py)."""

from lab.canary import StickyRouter


def test_sticky_assignment_survives_ramp_up():
    """Session đã gán stable ở 5% KHÔNG được đổi sang canary khi tăng lên 25% rồi 50%.

    Test này sẽ FAIL nếu `assign()` bốc thăm/đánh giá lại theo canary_percent ở mỗi lượt.
    """
    router = StickyRouter(salt="logix-test")
    router.set_percent(5)

    # Tìm một session có bucket trong [5, 25): ở 5% là stable, nếu tính lại ở 25% sẽ thành canary
    target_sid = next(f"sess-{i}" for i in range(1000) if 5 <= router.bucket(f"sess-{i}") < 25)
    assert router.assign(target_sid) == "stable"

    # Tăng tỉ lệ canary 5% -> 25% -> 50% -> 100%
    for pct in (25, 50, 100):
        router.set_percent(pct)
        assert router.assign(target_sid) == "stable"

    # Nhưng session MỚI có cùng vùng bucket thì đi vào canary
    new_sid = next(f"new-{i}" for i in range(1000) if 5 <= router.bucket(f"new-{i}") < 25)
    assert router.assign(new_sid) == "canary"


def test_abort_drains_existing_canary_and_routes_new_to_stable():
    """Khi abort:
    - Trả về danh sách session đang ở canary (sắp xếp tăng dần) để drain có kiểm soát.
    - Session đang ở canary vẫn giữ nguyên cohort canary cho tới khi end_session.
    - Mọi session mới đều đi về stable và canary_percent = 0.
    """
    router = StickyRouter(salt="logix-abort")
    router.set_percent(50)

    canary_sids = []
    stable_sids = []
    for i in range(40):
        sid = f"ticket-{i:02d}"
        cohort = router.assign(sid)
        if cohort == "canary":
            canary_sids.append(sid)
        else:
            stable_sids.append(sid)

    assert canary_sids and stable_sids

    to_drain = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert to_drain == sorted(canary_sids)

    # Session canary đang mở vẫn giữ nguyên canary (không bị giật sang stable giữa chừng)
    for sid in canary_sids:
        assert router.assign(sid) == "canary"

    # Session mới sau abort luôn đi stable (kể cả khi bucket = 0)
    for i in range(50):
        assert router.assign(f"after-abort-{i}") == "stable"

    # Sau khi đóng session và gọi lại, session mới (cùng id) sẽ đi stable vì đã abort
    first_canary = canary_sids[0]
    router.end_session(first_canary)
    assert router.assign(first_canary) == "stable"
