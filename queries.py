import math
from datetime import datetime, timedelta

from database import LEVELS, SERVICES, get_connection


def _check_range(name, value, minimum, maximum):
    if not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")


def _check_service(service):
    if service is None:
        return None
    service = service.strip().lower()
    if service not in SERVICES:
        raise ValueError("Unknown service. Choose one of: " + ", ".join(SERVICES))
    return service


def _since(hours, now=None):
    now = now or datetime.now()
    return (now - timedelta(hours=hours)).isoformat(timespec="seconds")


def _fetch(sql, params, db_path):
    conn = get_connection(db_path)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def percentile(values, pct):
    """Nearest-rank percentile, e.g. percentile(latencies, 95)."""
    if not values:
        raise ValueError("No values to calculate a percentile from")
    ordered = sorted(values)
    rank = max(1, math.ceil(pct * len(ordered) / 100))
    return ordered[rank - 1]


def log_summary(db_path=None):
    row = _fetch(
        "SELECT COUNT(*) AS total, MIN(timestamp) AS first_ts, "
        "MAX(timestamp) AS last_ts, "
        "COALESCE(SUM(level = 'ERROR'), 0) AS errors FROM logs",
        (),
        db_path,
    )[0]
    incidents = _fetch("SELECT COUNT(*) AS n FROM incidents", (), db_path)[0]["n"]
    total = row["total"]
    return {
        "total_requests": total,
        "services": list(SERVICES),
        "first_log": row["first_ts"],
        "last_log": row["last_ts"],
        "error_count": row["errors"],
        "error_rate_percent": round(100 * row["errors"] / total, 2) if total else 0,
        "incident_count": incidents,
    }


def error_rate_by_service(hours=24, db_path=None, now=None):
    _check_range("hours", hours, 1, 168)
    rows = _fetch(
        "SELECT service, COUNT(*) AS requests, "
        "COALESCE(SUM(level = 'ERROR'), 0) AS errors, "
        "ROUND(AVG(latency_ms), 1) AS avg_latency_ms "
        "FROM logs WHERE timestamp >= ? GROUP BY service",
        (_since(hours, now),),
        db_path,
    )
    services = []
    for row in rows:
        item = dict(row)
        item["error_rate_percent"] = round(100 * item["errors"] / item["requests"], 2)
        services.append(item)
    services.sort(key=lambda item: item["error_rate_percent"], reverse=True)
    return {"window_hours": hours, "services": services}


def recent_errors(service=None, limit=10, hours=24, db_path=None, now=None):
    _check_range("limit", limit, 1, 50)
    _check_range("hours", hours, 1, 168)
    service = _check_service(service)

    conditions = ["level = 'ERROR'", "timestamp >= ?"]
    params = [_since(hours, now)]
    if service:
        conditions.append("service = ?")
        params.append(service)
    where = " AND ".join(conditions)

    total = _fetch(f"SELECT COUNT(*) AS n FROM logs WHERE {where}", params, db_path)[0]["n"]
    rows = _fetch(
        f"SELECT * FROM logs WHERE {where} ORDER BY timestamp DESC, id DESC LIMIT ?",
        params + [limit],
        db_path,
    )
    return {
        "window_hours": hours,
        "service": service or "all",
        "total_errors_in_window": total,
        "errors": [dict(row) for row in rows],
    }


def slowest_endpoints(hours=24, limit=5, db_path=None, now=None):
    _check_range("hours", hours, 1, 168)
    _check_range("limit", limit, 1, 20)
    rows = _fetch(
        "SELECT service, endpoint, latency_ms FROM logs WHERE timestamp >= ?",
        (_since(hours, now),),
        db_path,
    )

    groups = {}
    for row in rows:
        groups.setdefault((row["service"], row["endpoint"]), []).append(
            row["latency_ms"]
        )

    endpoints = []
    for (service, endpoint), values in groups.items():
        endpoints.append(
            {
                "service": service,
                "endpoint": endpoint,
                "requests": len(values),
                "avg_latency_ms": round(sum(values) / len(values), 1),
                "p95_latency_ms": percentile(values, 95),
                "max_latency_ms": max(values),
            }
        )
    endpoints.sort(key=lambda item: item["p95_latency_ms"], reverse=True)
    return {"window_hours": hours, "slowest_endpoints": endpoints[:limit]}


def search_logs(
    service=None,
    endpoint=None,
    min_status=None,
    max_status=None,
    level=None,
    min_latency_ms=None,
    hours=24,
    limit=10,
    db_path=None,
    now=None,
):
    _check_range("limit", limit, 1, 50)
    _check_range("hours", hours, 1, 168)
    service = _check_service(service)

    conditions = ["timestamp >= ?"]
    params = [_since(hours, now)]

    if service:
        conditions.append("service = ?")
        params.append(service)
    if endpoint:
        endpoint = endpoint.strip().lower()
        if not endpoint.startswith("/"):
            endpoint = "/" + endpoint
        conditions.append("endpoint = ?")
        params.append(endpoint)
    if min_status is not None:
        _check_range("min_status", min_status, 100, 599)
        conditions.append("status_code >= ?")
        params.append(min_status)
    if max_status is not None:
        _check_range("max_status", max_status, 100, 599)
        conditions.append("status_code <= ?")
        params.append(max_status)
    if min_status is not None and max_status is not None and min_status > max_status:
        raise ValueError("min_status must not be greater than max_status")
    if level:
        level = level.strip().upper()
        if level not in LEVELS:
            raise ValueError("level must be one of: " + ", ".join(LEVELS))
        conditions.append("level = ?")
        params.append(level)
    if min_latency_ms is not None:
        _check_range("min_latency_ms", min_latency_ms, 0, 600000)
        conditions.append("latency_ms >= ?")
        params.append(min_latency_ms)

    sql = (
        "SELECT * FROM logs WHERE "
        + " AND ".join(conditions)
        + " ORDER BY timestamp DESC, id DESC LIMIT ?"
    )
    rows = _fetch(sql, params + [limit], db_path)
    return {
        "window_hours": hours,
        "matches_returned": len(rows),
        "logs": [dict(row) for row in rows],
    }


def list_incidents(days=7, service=None, db_path=None, now=None):
    _check_range("days", days, 1, 7)
    service = _check_service(service)
    now = now or datetime.now()
    since = (now - timedelta(days=days)).isoformat(timespec="seconds")

    sql = "SELECT * FROM incidents WHERE start_time >= ?"
    params = [since]
    if service:
        sql += " AND service = ?"
        params.append(service)
    sql += " ORDER BY start_time DESC"

    incidents = []
    for row in _fetch(sql, params, db_path):
        item = dict(row)
        start = datetime.fromisoformat(item["start_time"])
        end = datetime.fromisoformat(item["end_time"])
        item["duration_minutes"] = round((end - start).total_seconds() / 60)
        incidents.append(item)

    return {
        "window_days": days,
        "service": service or "all",
        "incident_count": len(incidents),
        "incidents": incidents,
    }