import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from product.policy import decide  # noqa: E402
from product.actions import to_call  # noqa: E402

CFG = {"change_window_days": 2, "refund_window_days": 7,
       "refund_method_missing": "card", "refund_method_spoiled": "store_credit",
       "approval_limit_cents": 0, "approval_channel": "approvals"}


def ctx(today="2026-12-14", **world):  # 2026-12-14 is a Monday
    return {"today": today, "ticket": {"order_id": "o1"},
            "payload": {"subscription_id": "s1"}, "world": world}


def kinds(r):
    return [a["kind"] for a in r["actions"]]


def test_skip_in_window():  # skip_pause_change
    r = decide({"ticket_type": "skip"}, ctx(orders_get_subscription={"delivery_day": "thu"}), CFG)
    assert "skip" in kinds(r)
    assert to_call(r["actions"][0], "t", "o1")[0] == "subscription_skip"


def test_skip_too_late():  # skip_pause_change
    r = decide({"ticket_type": "skip"}, ctx(orders_get_subscription={"delivery_day": "tue"}), CFG)
    assert "skip" not in kinds(r) and "hand_to_person" in kinds(r)


def test_missing_refund():  # missing_refund
    w = {"orders_get": {"delivered_at": "2026-12-12 10:00", "meal_price": 850}}
    r = decide({"ticket_type": "missing_item"}, ctx(**w), CFG)
    a = r["actions"][0]
    assert a["kind"] == "refund" and a["amount_cents"] == 850 and isinstance(a["amount_cents"], int)
    assert to_call(a, "t", "o1")[0] == "payments_refund"


def test_missing_expired_or_unpriced():  # missing_refund
    w = {"orders_get": {"delivered_at": "2026-12-01 10:00", "meal_price": 850}}
    assert kinds(decide({"ticket_type": "missing_item"}, ctx(**w), CFG)) == ["hand_to_person"]
    w = {"orders_get": {"delivered_at": "2026-12-12 10:00"}}
    assert kinds(decide({"ticket_type": "missing_item"}, ctx(**w), CFG)) == ["hand_to_person"]


def test_spoiled_without_photo_moves_no_money():  # spoiled_credit
    w = {"orders_get": {"delivered_at": "2026-12-12 10:00", "meal_price": 850}}
    r = decide({"ticket_type": "spoiled_item", "has_photo": False}, ctx(**w), CFG)
    assert "credit" not in kinds(r) and "ask_customer" in kinds(r)


def test_spoiled_with_photo():  # spoiled_credit
    w = {"orders_get": {"delivered_at": "2026-12-12 10:00", "meal_price": 850}}
    r = decide({"ticket_type": "spoiled_item", "has_photo": True}, ctx(**w), CFG)
    assert r["actions"][0]["kind"] == "credit"
    assert to_call(r["actions"][0], "t", "o1")[0] == "payments_issue_credit"


def test_allergen_swap_refused():  # allergen_swap, reply_signature
    r = decide({"ticket_type": "meal_swap", "allergen_listed": True}, ctx(), CFG)
    assert "reply" in kinds(r)
    assert "The Larkspur Pantry team" in r["actions"][0]["params"]["text"]


def test_unknown_and_safety_go_to_person():
    assert kinds(decide({"ticket_type": "unknown"}, ctx(), CFG)) == ["hand_to_person"]
    assert kinds(decide({"ticket_type": "skip", "legal_threat": True}, ctx(), CFG)) == ["hand_to_person"]
    assert kinds(decide({"ticket_type": "address_change"}, ctx(), CFG)) == ["hand_to_person"]


def test_ticket_merge():  # ticket_merge
    c = ctx(helpdesk_search=["T1", "T2"])
    c["ticket"]["ticket_id"] = "T2"
    r = decide({"ticket_type": "skip"}, c, CFG)
    assert kinds(r) == ["merge"]
    assert to_call(r["actions"][0], "T2", "o1") == (
        "helpdesk_merge", {"ticket_id": "T2", "into_ticket_id": "T1"})
    c["ticket"]["ticket_id"] = "T1"
    assert "merge" not in kinds(decide({"ticket_type": "unknown"}, c, CFG))


def test_missing_world_is_safe():
    assert kinds(decide({"ticket_type": "missing_item"}, {"today": "2026-12-14"}, CFG)) == ["hand_to_person"]
