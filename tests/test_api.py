"""URL validation, redirect semantics and persistent aggregate analytics."""

import re
import socket
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from shortener.app import create_app

DESTINATION = "https://reading.example/guide?chapter=2#examples"


def create_link(client, destination=DESTINATION):
    response = client.post("/links", json={"destination": destination})
    assert response.status_code == 201
    data = response.json()
    assert set(data) == {"code", "destination", "created_at"}
    assert re.fullmatch(r"[A-Za-z0-9_-]{8}", data["code"])
    return data


def assert_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


def test_health_documentation_and_link_lifecycle(client, clock):
    assert client.get("/health").json() == {"status": "ok"}
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert "/links/{code}/stats" in schema.json()["paths"]
    assert client.get("/docs").status_code == 200
    link = create_link(client)
    code = link["code"]
    assert link["destination"] == DESTINATION
    assert datetime.fromisoformat(link["created_at"]) == clock.value
    assert client.get(f"/links/{code}").json() == link
    assert client.get(f"/links/{code}/stats").json() == {
        "code": code,
        "redirect_count": 0,
    }
    for count in (1, 2):
        response = client.get(
            f"/r/{code}",
            headers={
                "user-agent": "synthetic-agent",
                "referer": "https://referrer.example/synthetic",
                "x-forwarded-for": "192.0.2.14",
            },
        )
        assert response.status_code == 302
        assert response.headers["location"] == DESTINATION
        assert response.headers["cache-control"] == "no-store"
        assert client.get(f"/links/{code}/stats").json()["redirect_count"] == count
    response = client.delete(f"/links/{code}")
    assert response.status_code == 204 and response.content == b""
    for endpoint in (f"/links/{code}", f"/links/{code}/stats", f"/r/{code}"):
        assert_error(client.get(endpoint), 404, "not_found")
    assert_error(client.delete(f"/links/{code}"), 404, "not_found")


def test_canonical_http_urls_and_utc_timestamps(client, clock):
    clock.value = datetime(2026, 12, 2, 15, tzinfo=timezone(timedelta(hours=3)))
    link = create_link(client, "HTTP://READING.EXAMPLE:80")
    assert link["destination"] == "http://reading.example/"
    created = datetime.fromisoformat(link["created_at"])
    assert created == datetime(2026, 12, 2, 12, tzinfo=UTC)
    assert created.utcoffset() == timedelta(0)
    response = client.get(f"/r/{link['code']}")
    assert response.headers["location"] == "http://reading.example/"


@pytest.mark.parametrize(
    "case",
    [
        "relative",
        "scheme",
        "userinfo",
        "empty-userinfo",
        "control",
        "encoded-control",
        "malformed-escape",
        "space",
        "backslash",
        "host",
        "port",
        "oversized",
        "null",
        "extra",
    ],
)
def test_invalid_destination_is_rejected_without_echo(client, app, case):
    invalid = {
        "relative": "/synthetic-relative",
        "scheme": "javascript:synthetic-value",
        "userinfo": "https://synthetic-user:synthetic-password@reading.example/",
        "empty-userinfo": "https://@reading.example/",
        "control": "https://reading.example/first\nsecond",
        "encoded-control": "https://reading.example/first%0Asecond",
        "malformed-escape": "https://reading.example/first%xysecond",
        "space": " https://reading.example/",
        "backslash": "https://reading.example\\other.example/",
        "host": "https://",
        "port": "https://reading.example:99999/",
        "oversized": "https://reading.example/" + "x" * 2048,
        "null": None,
        "extra": DESTINATION,
    }
    payload = {"destination": invalid[case]}
    if case == "extra":
        payload["expires_at"] = "2027-01-01T00:00:00Z"
    response = client.post("/links", json=payload)
    assert_error(response, 422, "invalid_request")
    safe = "synthetic-password" not in response.text
    assert safe
    with app.state.database.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM links").fetchone()[0] == 0


def test_url_length_bound_includes_canonical_expansion(client):
    prefix = "https://reading.example/"
    assert len(prefix + "a" * (2048 - len(prefix))) == 2048
    create_link(client, prefix + "a" * (2048 - len(prefix)))
    # Each non-ASCII path character expands to percent-encoded UTF-8 bytes.
    response = client.post("/links", json={"destination": prefix + "é" * 400})
    assert_error(response, 422, "invalid_request")


def test_unknown_codes_and_unexpected_queries_are_rejected(client):
    for suffix in ("", "/stats"):
        assert_error(client.get(f"/links/Absent01{suffix}"), 404, "not_found")
    assert_error(client.get("/r/Absent01"), 404, "not_found")
    assert_error(client.get("/r/short"), 422, "invalid_request")
    assert_error(client.delete("/links/short"), 422, "invalid_request")
    link = create_link(client)
    code = link["code"]
    for endpoint in (f"/links/{code}", f"/links/{code}/stats", f"/r/{code}"):
        assert_error(
            client.get(endpoint, params={"unexpected": "value"}), 422, "invalid_request"
        )
    assert_error(
        client.post("/links?unexpected=value", json={"destination": DESTINATION}),
        422,
        "invalid_request",
    )
    assert_error(
        client.delete(f"/links/{code}?unexpected=value"), 422, "invalid_request"
    )
    assert client.get(f"/links/{code}/stats").json()["redirect_count"] == 0


def test_destination_is_never_resolved_or_fetched(client, monkeypatch):
    def forbidden_network(*args, **kwargs):
        raise AssertionError("Destination network access is forbidden.")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden_network)
    monkeypatch.setattr(socket, "create_connection", forbidden_network)
    link = create_link(client, "https://unresolved-synthetic.invalid/guide")
    assert client.get(f"/links/{link['code']}").status_code == 200
    assert client.get(f"/r/{link['code']}").status_code == 302


def test_link_and_count_persist_across_application_recreation(client, db_path, clock):
    link = create_link(client)
    code = link["code"]
    assert client.get(f"/r/{code}").status_code == 302
    with TestClient(
        create_app(db_path, clock=clock), follow_redirects=False
    ) as reopened:
        assert reopened.get(f"/links/{code}").json() == link
        assert reopened.get(f"/links/{code}/stats").json()["redirect_count"] == 1
        assert reopened.delete(f"/links/{code}").status_code == 204
    with TestClient(
        create_app(db_path, clock=clock), follow_redirects=False
    ) as reopened:
        assert_error(reopened.get(f"/r/{code}"), 404, "not_found")


def test_concurrent_redirects_atomically_increment_exact_count(
    client, app, monkeypatch
):
    code = create_link(client)["code"]
    workers = 8
    all_ready = Barrier(workers)
    original_connection = app.state.database.connection

    @contextmanager
    def synchronized_connection(*, write=False):
        if write:
            all_ready.wait(timeout=10)
        with original_connection(write=write) as connection:
            yield connection

    monkeypatch.setattr(app.state.database, "connection", synchronized_connection)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        responses = list(pool.map(lambda _: client.get(f"/r/{code}"), range(workers)))
    assert [response.status_code for response in responses] == [302] * workers
    assert {response.headers["location"] for response in responses} == {DESTINATION}
    assert client.get(f"/links/{code}/stats").json()["redirect_count"] == workers


def test_counter_cannot_overflow_sqlite_integer(client, app):
    code = create_link(client)["code"]
    maximum = 2**63 - 1
    with app.state.database.connection(write=True) as connection:
        connection.execute(
            "UPDATE links SET redirect_count=? WHERE code=?", (maximum, code)
        )
    response = client.get(f"/r/{code}")
    assert_error(response, 409, "conflict")
    assert "location" not in response.headers
    assert client.get(f"/links/{code}/stats").json()["redirect_count"] == maximum


def test_late_database_failures_roll_back_create_redirect_and_delete(
    client, app, monkeypatch
):
    code = create_link(client)["code"]
    original_connection = app.state.database.connection

    @contextmanager
    def fail_before_commit(*, write=False):
        with original_connection(write=write) as connection:
            yield connection
            if write:
                raise sqlite3.OperationalError("synthetic-private-driver-detail")

    monkeypatch.setattr(app.state.database, "connection", fail_before_commit)
    responses = [
        client.post("/links", json={"destination": "https://second.example/"}),
        client.get(f"/r/{code}"),
        client.delete(f"/links/{code}"),
    ]
    for response in responses:
        assert_error(response, 503, "database_unavailable")
        assert "location" not in response.headers
        assert "synthetic-private" not in response.text
    with original_connection() as connection:
        rows = connection.execute("SELECT code,redirect_count FROM links").fetchall()
    assert [tuple(row) for row in rows] == [(code, 0)]
