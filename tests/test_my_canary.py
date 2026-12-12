from lab.canary import StickyRouter


def test_growth_only_affects_new_tickets():
    router = StickyRouter()
    # Chọn một ticket chắc chắn sẽ đổi nhóm nếu tính lại ở mức 25%.
    sid = next(str(i) for i in range(1000) if 5 <= router.bucket(str(i)) < 25)
    router.set_percent(5)
    assert router.assign(sid) == "stable"
    for percent in (25, 50, 100):
        router.set_percent(percent)
        assert router.assign(sid) == "stable"
    assert router.assign("new") == "canary"
    router.end_session(sid)
    assert router.assign(sid) == "canary"


def test_abort_drains_open_canaries_without_switching_them():
    router = StickyRouter()
    assert router.assign("old") == "stable"
    router.set_percent(100)
    for sid in ("T9", "T2", "T1"):
        assert router.assign(sid) == "canary"
    router.end_session("T2")
    assert router.abort() == ["T1", "T9"]
    assert router.aborted and router.canary_percent == 0
    assert router.assign("T9") == "canary"
    assert router.assign("T2") == "stable"
    router.set_percent(100)
    assert router.assign("new") == "stable"
    router.end_session("T9")
    assert router.abort() == ["T1"]


def test_bucket_equal_to_threshold_is_stable():
    router = StickyRouter(salt="dispatch")
    router.set_percent(router.bucket("T003"))
    assert router.assign("T003") == "stable"
