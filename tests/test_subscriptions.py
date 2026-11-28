"""Tests for subscriptions core logic."""

import pytest

import subscriptions

@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """Point the JSON store at a temp file so tests never touch real data."""
    monkeypatch.setattr(subscriptions, "DATA_FILE", str(tmp_path / "subscriptions.json"))
    return tmp_path

def test_add_list_delete_subscription():
    r = subscriptions.add_subscription(**{'name': 'Test Name', 'category': 'Test Category', 'cost': 10.5, 'cycle': 'monthly', 'renewal_date': '2026-11-27', 'notes': 'Test Notes'})
    assert r["id"] == 1
    assert len(subscriptions.list_subscriptions()) == 1
    deleted = subscriptions.delete_subscription(1)
    assert deleted["id"] == 1
    assert subscriptions.list_subscriptions() == []

def test_delete_missing_subscription_raises():
    with pytest.raises(subscriptions.SubscriptionError):
        subscriptions.delete_subscription(999)

def test_add_subscription_blank_required_raises():
    with pytest.raises(subscriptions.SubscriptionError):
        subscriptions.add_subscription(**{'name': '   ', 'category': 'Test Category', 'cost': 10.5, 'cycle': 'monthly', 'renewal_date': '2026-11-27', 'notes': 'Test Notes'})

def test_add_subscription_negative_raises():
    with pytest.raises(subscriptions.SubscriptionError):
        subscriptions.add_subscription(**{'name': 'Test Name', 'category': 'Test Category', 'cost': -1, 'cycle': 'monthly', 'renewal_date': '2026-11-27', 'notes': 'Test Notes'})


def test_monthly_cost_yearly_split():
    subscriptions.add_subscription(name="Domain", category="Web", cost=12000.0, cycle="yearly", renewal_date="2027-01-01", notes="")
    assert subscriptions.monthly_cost(subscriptions.get_subscription(1)) == 1000.0
    assert subscriptions.total_monthly_cost() == 1000.0
    assert subscriptions.total_yearly_cost() == 12000.0


def test_renew_advances_monthly():
    subscriptions.add_subscription(name="Music", category="Streaming", cost=500.0, cycle="monthly", renewal_date="2026-12-15", notes="")
    r = subscriptions.renew(1)
    assert r["renewal_date"] == "2027-01-15"


def test_upcoming_renewals_window():
    import datetime as _dt
    subscriptions.add_subscription(name="Soon", category="X", cost=100.0, cycle="monthly", renewal_date="2026-12-01", notes="")
    rows = subscriptions.upcoming_renewals(30, today=_dt.date(2026, 11, 27))
    assert len(rows) == 1 and rows[0]["days_left"] == 4
