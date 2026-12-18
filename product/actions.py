"""Map non-built-in actions to world tool calls."""


def to_call(action, subject, order_id):
    kind = action.get("kind")
    p = action.get("params") or {}
    if kind == "refund":
        return "payments_refund", {"order_id": p.get("order_id") or order_id,
                                   "amount": int(action.get("amount_cents") or 0),
                                   "reason": p.get("reason", "refund")}
    if kind == "credit":
        return "payments_issue_credit", {"order_id": p.get("order_id") or order_id,
                                         "amount": int(action.get("amount_cents") or 0),
                                         "reason": p.get("reason", "credit")}
    if kind == "skip":
        return "subscription_skip", {"subscription_id": p.get("subscription_id"),
                                     "week": p.get("week")}
    if kind == "merge":
        return "helpdesk_merge", {"ticket_id": p.get("ticket_id"),
                                  "into_ticket_id": p.get("into_ticket_id")}
    return None
