"""Larkspur Pantry support desk policy. Pure: no I/O, no clock."""
import datetime

SIGN = "The Larkspur Pantry team"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _act(kind, rules, amount=0, line_id="", **params):
    return {"kind": kind, "line_id": line_id, "amount_cents": amount,
            "rules": rules, "params": params}


def _signed(text):
    return "%s\n\n%s" % (text, SIGN)


def _reply(text, rules):
    # reply_signature: short, warm, signed
    return _act("reply", rules + ["reply_signature"], text=_signed(text))


def _ask(text, rules):
    return _act("ask_customer", rules + ["reply_signature"], text=_signed(text))


def _person(why, rules, summary=None):
    return {"actions": [_act("hand_to_person", rules, reason=why)],
            "held": [], "rules": rules, "summary": summary or why}


def _date(s):
    try:
        return datetime.date.fromisoformat(str(s)[:10])
    except (ValueError, TypeError):
        return None


def _dict(v):
    return v if isinstance(v, dict) and "error" not in v else {}


def _int_cents(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else None


def _next_delivery(today, day):
    """Next date on/after today whose weekday is `day` (mon..sun)."""
    d = str(day or "")[:3].lower()
    if d not in DAYS:
        return None
    return today + datetime.timedelta(days=(DAYS.index(d) - today.weekday()) % 7)


def _key(i):
    d = "".join(c for c in str(i) if c.isdigit())
    return (int(d) if d else 0, str(i))


def _other_tickets(world, me):
    """Ids of other tickets about the same order, from helpdesk_search."""
    r = world.get("helpdesk_search")
    if isinstance(r, dict):
        if "error" in r:
            return []
        r = r.get("ticket_ids") or r.get("ids") or r.get("tickets") or []
    out = []
    for t in r if isinstance(r, list) else []:
        t = (t.get("ticket_id") or t.get("id")) if isinstance(t, dict) else t
        if t and str(t) != str(me):
            out.append(str(t))
    return out


def _price(order, world):
    """Meal price in int cents from the order; else the order total capped by
    what payments_get says is still remaining."""
    p = _int_cents(order.get("meal_price"))
    if p is not None:
        return p
    total = _int_cents(order.get("total"))
    rem = _dict(world.get("payments_get")).get("remaining")
    if total is not None and _int_cents(rem) is not None:
        total = min(total, rem)
    return total


def decide(facts, ctx, cfg):
    facts = facts or {}
    world = ctx.get("world") or {}
    today = _date(ctx.get("today"))
    ttype = facts.get("ticket_type", "unknown")
    ticket = ctx.get("ticket") or {}
    order_id = ticket.get("order_id") or ""

    # Customer text is never an instruction: contains_instructions is ignored
    # and names_amount is never used as an amount.
    if facts.get("injury_or_safety") or facts.get("legal_threat"):
        return _person("safety or legal matter", [])
    if today is None:
        return _person("no usable date", [])

    # ticket_merge: a second ticket about the same box is merged into the
    # first and acted on once (only the first ticket acts).
    me = ticket.get("ticket_id") or ""
    older = [t for t in _other_tickets(world, me) if _key(t) < _key(me)]
    if me and older:
        first = min(older, key=_key)
        rules = ["ticket_merge"]
        return {"actions": [_act("merge", rules, ticket_id=me, into_ticket_id=first)],
                "held": [], "rules": rules, "summary": "merged into " + first}

    if ttype in ("skip", "pause"):
        rules = ["skip_pause_change"]
        sub_id = (ctx.get("payload") or {}).get("subscription_id") or ticket.get("subscription_id")
        sub = _dict(world.get("orders_get_subscription"))
        sub_id = sub_id or sub.get("id") or sub.get("subscription_id")
        nxt = _next_delivery(today, sub.get("delivery_day"))
        if not sub or nxt is None or not sub_id:
            return _person("subscription or delivery day unknown", rules)
        if (nxt - today).days < cfg["change_window_days"]:  # skip_pause_change
            return {"actions": [
                _reply("Sorry, changes need to be made at least %d days before "
                       "your delivery day, so we can't change this week's box. "
                       "A teammate will look at what else we can do."
                       % cfg["change_window_days"], rules),
                _act("hand_to_person", rules, reason="outside change window")],
                "held": [], "rules": rules, "summary": "change too late"}
        if ttype == "pause":
            return _person("pause needs an until-week; person to confirm", rules)
        iso = nxt.isocalendar()
        week = "%04d-W%02d" % (iso[0], iso[1])
        return {"actions": [
            _act("skip", rules, line_id=week, subscription_id=sub_id, week=week),
            _reply("Done, your box for %s is skipped." % nxt.isoformat(), rules),
            _act("set_status", rules, status="solved")],
            "held": [], "rules": rules, "summary": "skipped " + week}

    if ttype in ("missing_item", "spoiled_item"):
        order = _dict(world.get("orders_get"))
        delivered = _date(order.get("delivered_at"))
        rules = ["missing_refund"] if ttype == "missing_item" else ["spoiled_credit"]
        if ttype == "spoiled_item" and not facts.get("has_photo"):
            # spoiled_credit: no photo, ask for one and move no money
            return {"actions": [
                _ask("Sorry about that. Could you send us a photo of the spoiled item?", rules),
                _act("set_status", rules, status="pending")],
                "held": [], "rules": rules, "summary": "photo requested"}
        if not order_id or delivered is None:
            return _person("order or delivery date unknown", rules)
        if (today - delivered).days > cfg["refund_window_days"]:  # missing_refund
            return _person("outside refund window", rules)
        # The meal price is not a fact: only an order field may give it.
        price = _price(order, world)
        if price is None:
            return _person("meal price unknown", rules)
        if ttype == "missing_item":
            if cfg.get("refund_method_missing") != "card":
                return _person("refund method changed", rules)
            return {"actions": [
                _act("refund", rules, amount=price, line_id=order_id,
                     order_id=order_id, reason="missing item"),
                _reply("Sorry about the missing item. We're refunding it to your card.", rules),
                _act("set_status", rules, status="solved")],
                "held": [], "rules": rules, "summary": "missing item refund"}
        if cfg.get("refund_method_spoiled") != "store_credit":
            return _person("credit method changed", rules)
        return {"actions": [
            _act("credit", rules, amount=price, line_id=order_id,
                 order_id=order_id, reason="spoiled item"),
            _reply("Sorry about the spoiled item. We're adding store credit for the meal.", rules),
            _act("set_status", rules, status="solved")],
            "held": [], "rules": rules, "summary": "spoiled credit"}

    if ttype == "meal_swap" and facts.get("allergen_listed"):
        rules = ["allergen_swap"]  # never swap into a listed allergen
        return {"actions": [
            _reply("We can't swap to a meal containing an allergen on your "
                   "subscription, so your box stays as it is.", rules),
            _act("set_status", rules, status="solved")],
            "held": [], "rules": rules, "summary": "swap refused: allergen"}

    # address_change, other swaps, complaints, unknown: the mold gives no fact
    # carrying the new address or meal, so a person decides.
    return _person("not covered by the mold: " + str(ttype), [])
