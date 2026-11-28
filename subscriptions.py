#!/usr/bin/env python3
"""Subscription Manager — Track recurring subscriptions, renewal dates, and monthly costs.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules. They raise :class:`SubscriptionError` on bad input or a missing
record instead of printing or exiting, so the command-line app and
the Flask web app (``app.py``) can both use them. Data is stored as
JSON in ``subscriptions.json`` next to this file. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subscriptions.json")

DATA_KEYS = ['subscriptions']

class SubscriptionError(ValueError):
    """Raised when an operation is invalid (bad input, missing record)."""


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load_data() -> dict:
    """Load the whole store; missing/corrupt file -> empty store."""
    if not os.path.exists(DATA_FILE):
        return {k: [] for k in DATA_KEYS}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting empty.",
                  file=sys.stderr)
            return {k: [] for k in DATA_KEYS}
    if not isinstance(data, dict):
        return {k: [] for k in DATA_KEYS}
    for k in DATA_KEYS:
        data.setdefault(k, [])
    return data


def save_data(data: dict) -> None:
    """Persist the whole store as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(items: list[dict]) -> int:
    """Return the next free id for a list of records."""
    return max((r["id"] for r in items), default=0) + 1


def find(items: list[dict], record_id: int) -> dict | None:
    """Return the record with ``record_id``, or ``None``."""
    for r in items:
        if r["id"] == record_id:
            return r
    return None


def parse_date(value: str, name: str = "date") -> date:
    """Parse a ``YYYY-MM-DD`` string; raise SubscriptionError on bad input."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise SubscriptionError(f"invalid {name} {value!r}: expected YYYY-MM-DD")


def parse_float(value, name: str = "value") -> float:
    """Parse a number; raise SubscriptionError on bad input."""
    try:
        return float(value)
    except (TypeError, ValueError):
        raise SubscriptionError(f"invalid {name} {value!r}: expected a number")


def parse_int(value, name: str = "value") -> int:
    """Parse an integer; raise SubscriptionError on bad input."""
    try:
        return int(value)
    except (TypeError, ValueError):
        raise SubscriptionError(f"invalid {name} {value!r}: expected a whole number")


def _require_str(value, name: str) -> str:
    value = (value or "").strip() if isinstance(value, str) else value
    if not value or not isinstance(value, str):
        raise SubscriptionError(f"{name} is required.")
    return value


def _validate(field: dict, value):
    """Validate/coerce one field value; returns the stored value."""
    name, typ = field["name"], field["type"]
    if value is None or value == "":
        if field.get("required"):
            raise SubscriptionError(f"{field['label']} is required.")
        return field.get("default")
    if typ == "str":
        value = str(value).strip()
        if field.get("required") and not value:
            raise SubscriptionError(f"{field['label']} is required.")
        return value
    if typ == "float":
        value = parse_float(value, field["label"])
        if value < 0:
            raise SubscriptionError(f"{field['label']} cannot be negative.")
        return value
    if typ == "int":
        value = parse_int(value, field["label"])
        if value < 0:
            raise SubscriptionError(f"{field['label']} cannot be negative.")
        return value
    if typ == "date":
        if isinstance(value, date):
            return value.isoformat()
        return parse_date(str(value), field["label"]).isoformat()
    if typ == "select":
        value = str(value).strip()
        if value not in (field.get("choices") or []):
            raise SubscriptionError(f"invalid {field['label']} {value!r}: expected one of "
                        f"{chr(44).join(field['choices'])}.")
        return value
    return value


# ---------------------------------------------------------------------------
# Subscriptions
# ---------------------------------------------------------------------------

FIELDS_SUBSCRIPTION = [{'name': 'name', 'type': 'str', 'label': 'Name', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'category', 'type': 'str', 'label': 'Category', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'cost', 'type': 'float', 'label': 'Cost (Rs)', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'cycle', 'type': 'select', 'label': 'Billing cycle', 'required': True, 'default': None, 'choices': ['monthly', 'yearly'], 'step': None}, {'name': 'renewal_date', 'type': 'date', 'label': 'Renewal date', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'notes', 'type': 'str', 'label': 'Notes', 'required': False, 'default': None, 'choices': None, 'step': None}]


def add_subscription(name=None, category=None, cost=None, cycle=None, renewal_date=None, notes=None) -> dict:
    """Create a subscription, persist it and return it."""
    data = load_data()
    record = {"id": next_id(data["subscriptions"])}
    for field in FIELDS_SUBSCRIPTION:
        record[field["name"]] = _validate(field, locals()[field["name"]])
    data["subscriptions"].append(record)
    save_data(data)
    return record


def list_subscriptions() -> list[dict]:
    """Return all subscriptions."""
    return load_data()["subscriptions"]


def get_subscription(record_id: int) -> dict:
    """Return one subscription or raise SubscriptionError."""
    record = find(load_data()["subscriptions"], record_id)
    if record is None:
        raise SubscriptionError(f"No subscription with id {record_id}.")
    return record


def update_subscription(record_id: int, name=None, category=None, cost=None, cycle=None, renewal_date=None, notes=None) -> tuple[dict, list[str]]:
    """Update a subscription; returns ``(record, changed_fields)``."""
    data = load_data()
    record = find(data["subscriptions"], record_id)
    if record is None:
        raise SubscriptionError(f"No subscription with id {record_id}.")
    changed: list[str] = []
    for field in FIELDS_SUBSCRIPTION:
        value = locals()[field["name"]]
        if value is not None and value != "":
            record[field["name"]] = _validate(field, value)
            changed.append(field["label"])
    if not changed:
        raise SubscriptionError("Nothing to change.")
    save_data(data)
    return record, changed


def delete_subscription(record_id: int) -> dict:
    """Delete a subscription and return it."""
    data = load_data()
    record = find(data["subscriptions"], record_id)
    if record is None:
        raise SubscriptionError(f"No subscription with id {record_id}.")
    data["subscriptions"].remove(record)
    save_data(data)
    return record


def format_subscription(record: dict) -> str:
    """Render one subscription as a line for the command line."""
    bits = [f"{f['name']}={record.get(f['name'], '-')}" for f in FIELDS_SUBSCRIPTION]
    return f"[{record['id']}] " + " | ".join(bits)


def monthly_cost(sub: dict) -> float:
    """Monthly equivalent cost of one subscription."""
    return sub["cost"] if sub["cycle"] == "monthly" else round(sub["cost"] / 12, 2)


def total_monthly_cost() -> float:
    """Combined monthly cost of all subscriptions."""
    return round(sum(monthly_cost(s) for s in load_data()["subscriptions"]), 2)


def total_yearly_cost() -> float:
    """Combined yearly cost of all subscriptions."""
    return round(sum(s["cost"] if s["cycle"] == "yearly" else s["cost"] * 12
                     for s in load_data()["subscriptions"]), 2)


def upcoming_renewals(days: int = 30, today: date | None = None) -> list[dict]:
    """Subscriptions renewing within ``days`` days, soonest first."""
    today = today or date.today()
    out = []
    for s in load_data()["subscriptions"]:
        delta = (parse_date(s["renewal_date"]) - today).days
        if 0 <= delta <= days:
            out.append({**s, "days_left": delta})
    return sorted(out, key=lambda s: s["days_left"])


def renew(subscription_id: int) -> dict:
    """Advance a subscription's renewal date by one billing cycle."""
    data = load_data()
    sub = find(data["subscriptions"], subscription_id)
    if sub is None:
        raise SubscriptionError(f"No subscription with id {subscription_id}.")
    current = parse_date(sub["renewal_date"])
    if sub["cycle"] == "monthly":
        year, month = (current.year + 1, 1) if current.month == 12 else (current.year, current.month + 1)
        nxt = current.replace(year=year, month=month)
    else:
        nxt = current.replace(year=current.year + 1)
    sub["renewal_date"] = nxt.isoformat()
    save_data(data)
    return sub


def stats() -> list[dict]:
    """Dashboard stat cards."""
    data = load_data()
    soon = upcoming_renewals(30)
    return [
        {"label": "Subscriptions", "value": len(data["subscriptions"]), "class": ""},
        {"label": "Monthly cost (Rs)", "value": f"{total_monthly_cost():,.0f}", "class": ""},
        {"label": "Yearly cost (Rs)", "value": f"{total_yearly_cost():,.0f}", "class": ""},
        {"label": "Renewing in 30 days", "value": len(soon), "class": "amber" if soon else "green"},
    ]


# ---------------------------------------------------------------------------
# Command-line interface
# ---------------------------------------------------------------------------

def _cmd(fn, *args, **kwargs) -> int:
    """Run a service call, printing errors instead of crashing."""
    try:
        result = fn(*args, **kwargs)
    except SubscriptionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, dict):
        print(f"OK: {result}")
    elif isinstance(result, list):
        if not result:
            print("No records found.")
        for r in result:
            print(r if isinstance(r, str) else r)
    elif result is not None:
        print(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(prog="subscriptions.py",
        description="Subscription Manager — Track recurring subscriptions, renewal dates, and monthly costs.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add-subscription", help="Add a subscription.")
    p.add_argument("--name", default=None, help="Name.")
    p.add_argument("--category", default=None, help="Category.")
    p.add_argument("--cost", type=parse_float, default=None, help="Cost (Rs).")
    p.add_argument("--cycle", choices=['monthly', 'yearly'], default=None, help="Billing cycle.")
    p.add_argument("--renewal-date", type=parse_date, default=None, help="Renewal date.")
    p.add_argument("--notes", default=None, help="Notes.")
    p.set_defaults(func=lambda a: _cmd(add_subscription, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_SUBSCRIPTION}))

    p = sub.add_parser("list-subscriptions", help="List subscriptions.")
    p.set_defaults(func=lambda a: _cmd(list_subscriptions))

    p = sub.add_parser("delete-subscription", help="Delete a subscription.")
    p.add_argument("id", type=int, help="Subscription id.")
    p.set_defaults(func=lambda a: _cmd(delete_subscription, a.id))

    p = sub.add_parser("edit-subscription", help="Edit a subscription.")
    p.add_argument("id", type=int, help="Subscriptions id.")
    p.add_argument("--name", default=None, help="New name.")
    p.add_argument("--category", default=None, help="New category.")
    p.add_argument("--cost", type=parse_float, default=None, help="New cost (rs).")
    p.add_argument("--cycle", choices=['monthly', 'yearly'], default=None, help="New billing cycle.")
    p.add_argument("--renewal-date", type=parse_date, default=None, help="New renewal date.")
    p.add_argument("--notes", default=None, help="New notes.")
    p.set_defaults(func=lambda a: _cmd(update_subscription, a.id, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_SUBSCRIPTION}))


    p = sub.add_parser("upcoming", help="Subscriptions renewing soon.")
    p.add_argument("--days", type=int, default=30, help="Look-ahead window in days (default: 30).")
    def _up(a):
        rows = upcoming_renewals(a.days)
        if not rows:
            return f"No renewals in the next {a.days} days."
        return "\n".join(f"  [{r['id']}] {r['name']}: Rs {r['cost']:,.2f} ({r['cycle']}) renews {r['renewal_date']} (in {r['days_left']}d)" for r in rows)
    p.set_defaults(func=lambda a: _cmd(_up, a))
    p = sub.add_parser("renew", help="Advance a subscription's renewal date by one cycle.")
    p.add_argument("id", type=int, help="Subscription id.")
    p.set_defaults(func=lambda a: _cmd(renew, a.id))

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
