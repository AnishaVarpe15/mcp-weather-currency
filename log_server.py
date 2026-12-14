from mcp.server.fastmcp import FastMCP

import database
import queries

mcp = FastMCP("Log Monitor Server")


def _run(func, *args, **kwargs):
    """Run a query; return an error message instead of crashing the server."""
    try:
        return func(*args, **kwargs)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def get_log_summary():
    """Get an overview of the server logs: total requests, services, time
    range, overall error count and error rate, and the number of recorded
    incidents."""
    return _run(queries.log_summary)


@mcp.tool()
def get_error_rate_by_service(hours: int = 24):
    """Get requests, error count, error rate in percent and average latency
    in ms for each service (auth, payments, search, orders) over the last N
    hours (1 to 168). Sorted by error rate, highest first."""
    return _run(queries.error_rate_by_service, hours)


@mcp.tool()
def get_recent_errors(
    service: str | None = None, limit: int = 10, hours: int = 24
):
    """Get the most recent server errors (HTTP 5xx, level ERROR), newest
    first, with the total number of errors in the window. Optionally filter by
    service. hours is 1 to 168, limit is 1 to 50. Use this for questions like
    'show the latest errors'."""
    return _run(queries.recent_errors, service, limit, hours)


@mcp.tool()
def get_slowest_endpoints(hours: int = 24, limit: int = 5):
    """Get the slowest endpoints over the last N hours (1 to 168), ranked by
    95th percentile latency in ms, with request count, average and maximum
    latency. limit is 1 to 20."""
    return _run(queries.slowest_endpoints, hours, limit)


@mcp.tool()
def search_logs(
    service: str | None = None,
    endpoint: str | None = None,
    min_status: int | None = None,
    max_status: int | None = None,
    level: str | None = None,
    min_latency_ms: int | None = None,
    hours: int = 24,
    limit: int = 10,
):
    """Search individual log lines, newest first, with optional filters:
    service (auth, payments, search, orders), endpoint such as '/login',
    min_status and max_status (HTTP codes 100 to 599, e.g. 404), level (INFO,
    WARN or ERROR) and min_latency_ms for slow requests. hours is 1 to 168,
    limit is 1 to 50. For simple 'latest errors' questions prefer
    get_recent_errors."""
    return _run(
        queries.search_logs,
        service,
        endpoint,
        min_status,
        max_status,
        level,
        min_latency_ms,
        hours,
        limit,
    )


@mcp.tool()
def list_incidents(days: int = 7, service: str | None = None):
    """List recorded incidents (outages or degradations) from the last N days
    (1 to 7), newest first, with service, severity, summary, start and end
    time and duration in minutes. Optionally filter by service."""
    return _run(queries.list_incidents, days, service)


if __name__ == "__main__":
    database.ensure_database()
    mcp.run()