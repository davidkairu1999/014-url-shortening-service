"""Real secure randomness, uniqueness retries and bounded exhaustion."""

import re

from shortener import service


def test_generator_uses_secure_six_byte_randomness(monkeypatch):
    original = service.secrets.token_urlsafe
    requested = []

    def recording_token(nbytes):
        requested.append(nbytes)
        return original(nbytes)

    monkeypatch.setattr(service.secrets, "token_urlsafe", recording_token)
    code = service.generate_code()
    assert requested == [6]
    assert re.fullmatch(r"[A-Za-z0-9_-]{8}", code)


def test_collision_recovery_preserves_original_destination(client, monkeypatch):
    sequence = iter(["Repeated", "Repeated", "Unique02"])
    requested = []

    def predictable_code():
        code = next(sequence)
        requested.append(code)
        return code

    monkeypatch.setattr(service, "generate_code", predictable_code)
    first = client.post("/links", json={"destination": "https://first.example/"})
    second = client.post("/links", json={"destination": "https://second.example/"})
    assert first.status_code == second.status_code == 201
    assert requested == ["Repeated", "Repeated", "Unique02"]
    assert first.json()["code"] == "Repeated"
    assert second.json()["code"] == "Unique02"
    assert (
        client.get("/links/Repeated").json()["destination"] == "https://first.example/"
    )


def test_collision_exhaustion_is_bounded_and_leaves_storage_unchanged(
    client, app, monkeypatch
):
    requested = []

    def same_code():
        requested.append(None)
        return "Repeated"

    monkeypatch.setattr(service, "generate_code", same_code)
    first = client.post("/links", json={"destination": "https://first.example/"})
    assert first.status_code == 201
    requested.clear()
    response = client.post("/links", json={"destination": "https://second.example/"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert len(requested) == 5
    with app.state.database.connection() as connection:
        rows = connection.execute(
            "SELECT code,destination,redirect_count FROM links"
        ).fetchall()
    assert [tuple(row) for row in rows] == [("Repeated", "https://first.example/", 0)]


def test_noncollision_integrity_failure_is_not_retried(client, app, monkeypatch):
    requested = []

    def invalid_generated_code():
        requested.append(None)
        return "short"

    monkeypatch.setattr(service, "generate_code", invalid_generated_code)
    response = client.post("/links", json={"destination": "https://reading.example/"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert len(requested) == 1
    with app.state.database.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM links").fetchone()[0] == 0
