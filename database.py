import math
import os
import random
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(os.getenv("LOGS_DB", Path(__file__).parent / "logs.db"))
MAX_AGE_SECONDS = 12 * 60 * 60  # demo data is regenerated when older than this
DAYS_OF_DATA = 7

LEVELS = ("INFO", "WARN", "ERROR")

SERVICES = {
    "auth": ["/login", "/logout", "/register"],
    "payments": ["/pay", "/refund"],
    "search": ["/search", "/suggest"],
    "orders": ["/orders", "/orders/create"],
}
TRAFFIC_WEIGHTS = {"auth": 30, "payments": 15, "search": 35, "orders": 20}
BASE_LATENCY_MS = {"auth": 90, "payments": 300, "search": 180, "orders": 140}
INCIDENT_SUMMARIES = {
    "auth": "Login failures caused by an overloaded session store",
    "payments": "Payment gateway timeouts",
    "search": "Search index node became unresponsive",
    "orders": "Order database connection pool exhausted",
}

SCHEMA = [
    "DROP TABLE IF EXISTS logs",
    "DROP TABLE IF EXISTS incidents",
    """CREATE TABLE logs (
        id INTEGER PRIMARY KEY,
        timestamp TEXT NOT NULL,
        service TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        status_code INTEGER NOT NULL,
        latency_ms INTEGER NOT NULL,
        level TEXT NOT NULL
    )""",
    """CREATE TABLE incidents (
        id INTEGER PRIMARY KEY,
        service TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        severity TEXT NOT NULL,
        summary TEXT NOT NULL
    )""",
    "CREATE INDEX idx_logs_timestamp ON logs(timestamp)",
    "CREATE INDEX idx_logs_service_timestamp ON logs(service, timestamp)",
]


def get_connection(db_path=None):
    conn = sqlite3.connect(str(db_path or DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _make_log_row(rng, moment, service, in_incident):
    """Build one fake log line (without its id)."""
    endpoint = rng.choice(SERVICES[service])
    error_chance = 0.55 if in_incident else 0.012
    warn_chance = 0.10 if in_incident else 0.04

    roll = rng.random()
    if roll < error_chance:
        status = rng.choice([500, 502, 503, 504])
    elif roll < error_chance + warn_chance:
        status = rng.choice([400, 401, 403, 404, 429])
    else:
        status = rng.choice([200, 200, 200, 201, 204])

    latency = rng.lognormvariate(math.log(BASE_LATENCY_MS[service]), 0.45)
    if in_incident:
        latency *= rng.uniform(3, 6)
    latency_ms = max(5, int(latency))

    if status >= 500:
        level = "ERROR"
    elif status >= 400:
        level = "WARN"
    else:
        level = "INFO"

    return (
        moment.isoformat(timespec="seconds"),
        service,
        endpoint,
        status,
        latency_ms,
        level,
    )


def _make_incidents(rng, now, count=6):
    incidents = []
    services = list(SERVICES)
    for index in range(count):
        if index == 0:
            # One recent incident so questions about "today" have an answer.
            start = now - timedelta(minutes=rng.randint(90, 240))
            duration = rng.randint(20, 50)
        else:
            latest = DAYS_OF_DATA * 24 * 60 - 120
            start = now - timedelta(minutes=rng.randint(300, latest))
            duration = rng.randint(15, 90)

        service = rng.choice(services)
        if duration >= 60:
            severity = "high"
        elif duration >= 30:
            severity = "medium"
        else:
            severity = "low"

        incidents.append(
            {
                "service": service,
                "start": start,
                "end": start + timedelta(minutes=duration),
                "duration": duration,
                "severity": severity,
                "summary": INCIDENT_SUMMARIES[service],
            }
        )
    incidents.sort(key=lambda item: item["start"])
    return incidents


def create_database(db_path=None, count=6000, seed=42, now=None):
    """(Re)create the logs and incidents tables with synthetic data."""
    rng = random.Random(seed)
    now = now or datetime.now()
    incidents = _make_incidents(rng, now)
    services = list(SERVICES)
    weights = [TRAFFIC_WEIGHTS[name] for name in services]

    def in_incident(service, moment):
        return any(
            item["service"] == service and item["start"] <= moment <= item["end"]
            for item in incidents
        )

    rows = []
    for _ in range(count):
        seconds_ago = rng.randint(0, DAYS_OF_DATA * 24 * 3600)
        moment = now - timedelta(seconds=seconds_ago)
        service = rng.choices(services, weights=weights)[0]
        rows.append(_make_log_row(rng, moment, service, in_incident(service, moment)))

    # Extra log lines inside each incident, so it shows up clearly in the data.
    for item in incidents:
        for _ in range(item["duration"] * 3):
            moment = item["start"] + timedelta(
                seconds=rng.randint(0, item["duration"] * 60)
            )
            rows.append(_make_log_row(rng, moment, item["service"], True))

    rows.sort(key=lambda row: row[0])
    log_rows = [(number, *row) for number, row in enumerate(rows, 1)]
    incident_rows = [
        (
            number,
            item["service"],
            item["start"].isoformat(timespec="seconds"),
            item["end"].isoformat(timespec="seconds"),
            item["severity"],
            item["summary"],
        )
        for number, item in enumerate(incidents, 1)
    ]

    conn = get_connection(db_path)
    try:
        with conn:
            for statement in SCHEMA:
                conn.execute(statement)
            conn.executemany(
                "INSERT INTO logs VALUES (?, ?, ?, ?, ?, ?, ?)", log_rows
            )
            conn.executemany(
                "INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?)", incident_rows
            )
    finally:
        conn.close()
    return len(log_rows)


def ensure_database(db_path=None):
    """Create the database if it is missing or older than MAX_AGE_SECONDS."""
    path = Path(db_path or DB_PATH)
    if not path.exists() or time.time() - path.stat().st_mtime > MAX_AGE_SECONDS:
        create_database(path)