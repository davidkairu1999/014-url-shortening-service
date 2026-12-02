"""Short-code allocation and aggregate analytics in explicit transactions."""

import secrets
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime

from .database import Database
from .models import MAX_COUNTER, LinkCreate

MAX_COLLISION_ATTEMPTS = 5


def utcnow() -> datetime:
    return datetime.now(UTC)


def generate_code() -> str:
    """Six random bytes produce exactly eight URL-safe characters."""
    return secrets.token_urlsafe(6)


class ShortenerError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def missing_link() -> ShortenerError:
    return ShortenerError(404, "Link not found.")


class ShortenerService:
    def __init__(self, database: Database, *, clock: Callable[[], datetime] = utcnow):
        self.database = database
        self.clock = clock

    def _timestamp(self) -> str:
        now = self.clock()
        if (
            not isinstance(now, datetime)
            or now.tzinfo is None
            or now.utcoffset() is None
        ):
            raise ValueError("Clock must return an aware datetime.")
        return now.astimezone(UTC).isoformat()

    def create(self, data: LinkCreate) -> dict:
        created_at = self._timestamp()
        destination = str(data.destination)
        with self.database.connection(write=True) as connection:
            for _ in range(MAX_COLLISION_ATTEMPTS):
                code = generate_code()
                try:
                    connection.execute(
                        "INSERT INTO links (code, destination, created_at) "
                        "VALUES (?, ?, ?)",
                        (code, destination, created_at),
                    )
                except sqlite3.IntegrityError as error:
                    # Only an actual code collision is safe to retry.
                    if (
                        getattr(error, "sqlite_errorcode", None)
                        != sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY
                    ):
                        raise
                else:
                    return {
                        "code": code,
                        "destination": destination,
                        "created_at": created_at,
                    }
            raise ShortenerError(503, "Could not allocate a link code. Please retry.")

    def get(self, code: str) -> dict:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT code, destination, created_at FROM links WHERE code = ?",
                (code,),
            ).fetchone()
            if row is None:
                raise missing_link()
            return dict(row)

    def stats(self, code: str) -> dict:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT code, redirect_count FROM links WHERE code = ?", (code,)
            ).fetchone()
            if row is None:
                raise missing_link()
            return dict(row)

    def redirect(self, code: str) -> str:
        with self.database.connection(write=True) as connection:
            row = connection.execute(
                "SELECT destination FROM links WHERE code = ?", (code,)
            ).fetchone()
            if row is None:
                raise missing_link()
            updated = connection.execute(
                "UPDATE links SET redirect_count = redirect_count + 1 "
                "WHERE code = ? AND redirect_count < ?",
                (code, MAX_COUNTER),
            )
            if updated.rowcount != 1:
                raise ShortenerError(409, "Redirect counter limit reached.")
            return row["destination"]

    def delete(self, code: str) -> None:
        with self.database.connection(write=True) as connection:
            deleted = connection.execute("DELETE FROM links WHERE code = ?", (code,))
            if deleted.rowcount != 1:
                raise missing_link()
