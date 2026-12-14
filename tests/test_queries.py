import sqlite3
from datetime import datetime

import pytest

import database
import queries

NOW = datetime(2026, 12, 14, 12, 0, 0)


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("data") / "test.db"
    database.create_database(path, count=800, seed=1, now=NOW)
    return path


def raw(db, sql, params=()):
    conn = sqlite3.connect(db)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def test_database_has_logs_and_incidents(db):
    assert raw(db, "SELECT COUNT(*) FROM logs")[0][0] >= 800
    assert raw(db, "SELECT COUNT(*) FROM incidents")[0][0] == 6


def test_levels_match_status_codes(db):
    bad = raw(
        db,
        "SELECT COUNT(*) FROM logs WHERE "
        "(level = 'ERROR' AND status_code < 500) OR "
        "(level = 'WARN' AND (status_code < 400 OR status_code >= 500)) OR "
        "(level = 'INFO' AND status_code >= 400)",
    )[0][0]
    assert bad == 0


def test_incident_window_has_elevated_error_rate(db):
    service, start, end = raw(
        db, "SELECT service, start_time, end_time FROM incidents ORDER BY id LIMIT 1"
    )[0]
    total, errors = raw(
        db,
        "SELECT COUNT(*), SUM(level = 'ERROR') FROM logs "
        "WHERE service = ? AND timestamp BETWEEN ? AND ?",
        (service, start, end),
    )[0]
    assert total > 0
    assert errors / total > 0.3


def test_log_summary(db):
    total = raw(db, "SELECT COUNT(*) FROM logs")[0][0]
    summary = queries.log_summary(db_path=db)
    assert summary["total_requests"] == total
    assert summary["incident_count"] == 6
    assert set(summary["services"]) == set(database.SERVICES)


def test_error_rate_by_service(db):
    total = raw(db, "SELECT COUNT(*) FROM logs")[0][0]
    result = queries.error_rate_by_service(hours=168, db_path=db, now=NOW)
    services = result["services"]

    assert sum(s["requests"] for s in services) == total
    rates = [s["error_rate_percent"] for s in services]
    assert rates == sorted(rates, reverse=True)

    first = services[0]
    expected_errors = raw(
        db,
        "SELECT COUNT(*) FROM logs WHERE service = ? AND level = 'ERROR'",
        (first["service"],),
    )[0][0]
    assert first["errors"] == expected_errors


def test_recent_errors(db):
    service = raw(
        db,
        "SELECT service FROM logs WHERE level = 'ERROR' "
        "GROUP BY service ORDER BY COUNT(*) DESC LIMIT 1",
    )[0][0]
    result = queries.recent_errors(
        service=service, limit=5, hours=168, db_path=db, now=NOW
    )
    errors = result["errors"]
    assert 0 < len(errors) <= 5
    assert all(e["level"] == "ERROR" and e["service"] == service for e in errors)
    timestamps = [e["timestamp"] for e in errors]
    assert timestamps == sorted(timestamps, reverse=True)
    assert result["total_errors_in_window"] >= len(errors)


def test_recent_errors_rejects_unknown_service(db):
    with pytest.raises(ValueError, match="Unknown service"):
        queries.recent_errors(service="billing", db_path=db, now=NOW)


def test_slowest_endpoints_sorted_by_p95(db):
    result = queries.slowest_endpoints(hours=168, limit=3, db_path=db, now=NOW)
    endpoints = result["slowest_endpoints"]
    assert len(endpoints) == 3
    p95 = [e["p95_latency_ms"] for e in endpoints]
    assert p95 == sorted(p95, reverse=True)
    assert all(e["max_latency_ms"] >= e["p95_latency_ms"] for e in endpoints)


def test_percentile():
    assert queries.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert queries.percentile(list(range(1, 101)), 95) == 95
    assert queries.percentile([5], 95) == 5
    with pytest.raises(ValueError):
        queries.percentile([], 95)


def test_search_logs_filters(db):
    server_errors = queries.search_logs(
        min_status=500, hours=168, limit=50, db_path=db, now=NOW
    )
    assert server_errors["logs"]
    assert all(row["status_code"] >= 500 for row in server_errors["logs"])

    warnings = queries.search_logs(
        level="warn", hours=168, limit=50, db_path=db, now=NOW
    )
    assert warnings["logs"]
    assert all(row["level"] == "WARN" for row in warnings["logs"])

    slow = queries.search_logs(
        min_latency_ms=1000, hours=168, limit=50, db_path=db, now=NOW
    )
    assert all(row["latency_ms"] >= 1000 for row in slow["logs"])

    login = queries.search_logs(
        endpoint="login", hours=168, limit=50, db_path=db, now=NOW
    )
    assert all(row["endpoint"] == "/login" for row in login["logs"])


def test_search_logs_rejects_bad_input(db):
    with pytest.raises(ValueError, match="min_status"):
        queries.search_logs(min_status=700, db_path=db, now=NOW)
    with pytest.raises(ValueError, match="min_status"):
        queries.search_logs(min_status=500, max_status=400, db_path=db, now=NOW)
    with pytest.raises(ValueError, match="level"):
        queries.search_logs(level="debug", db_path=db, now=NOW)
    with pytest.raises(ValueError, match="hours"):
        queries.search_logs(hours=0, db_path=db, now=NOW)


def test_list_incidents(db):
    week = queries.list_incidents(days=7, db_path=db, now=NOW)
    assert week["incident_count"] == 6
    assert all(item["duration_minutes"] > 0 for item in week["incidents"])

    day = queries.list_incidents(days=1, db_path=db, now=NOW)
    assert 1 <= day["incident_count"] < 6

    service = week["incidents"][0]["service"]
    filtered = queries.list_incidents(days=7, service=service, db_path=db, now=NOW)
    assert all(item["service"] == service for item in filtered["incidents"])


def test_sql_injection_is_harmless(db):
    result = queries.search_logs(
        endpoint="/login' OR '1'='1", hours=168, db_path=db, now=NOW
    )
    assert result["logs"] == []

    with pytest.raises(ValueError):
        queries.recent_errors(service="auth'; DROP TABLE logs;--", db_path=db, now=NOW)

    total = raw(db, "SELECT COUNT(*) FROM logs")[0][0]
    assert queries.log_summary(db_path=db)["total_requests"] == total


def test_ensure_database_creates_missing_file(tmp_path):
    path = tmp_path / "new.db"
    database.ensure_database(path)
    assert path.exists()