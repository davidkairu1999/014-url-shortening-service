"""Bounded URL inputs and small public response models."""

import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StrictInt,
    field_validator,
)

MAX_URL_LENGTH = 2048
MAX_COUNTER = 2**63 - 1
CODE_PATTERN = r"^[A-Za-z0-9_-]{8}$"


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoQuery(APIModel):
    """The MVP does not accept query parameters on its own endpoints."""


class LinkCreate(APIModel):
    destination: HttpUrl = Field(repr=False)

    @field_validator("destination", mode="before")
    @classmethod
    def check_raw_url(cls, value):
        if (
            not isinstance(value, str)
            or not 1 <= len(value) <= MAX_URL_LENGTH
            or not value.isprintable()
            or any(character.isspace() for character in value)
            or "\\" in value
            or re.search(r"%(?![0-9a-f]{2})|%(?:0[0-9a-f]|1[0-9a-f]|7f)", value, re.I)
        ):
            raise ValueError("Destination must be a bounded, safe HTTP or HTTPS URL.")
        try:
            parts = urlsplit(value)
            valid = (
                parts.scheme.lower() in {"http", "https"}
                and bool(parts.netloc)
                and bool(parts.hostname)
                and "@" not in parts.netloc
                and not parts.netloc.endswith(":")
                and (parts.port is None or 1 <= parts.port <= 65535)
            )
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Destination must be an absolute URL without credentials.")
        return value

    @field_validator("destination")
    @classmethod
    def check_canonical_url(cls, value: HttpUrl) -> HttpUrl:
        if (
            len(str(value)) > MAX_URL_LENGTH
            or not value.host
            or value.username is not None
            or value.password is not None
            or value.port is not None
            and not 1 <= value.port <= 65535
        ):
            raise ValueError("Destination must be a bounded URL without credentials.")
        return value


class Link(APIModel):
    code: Annotated[str, Field(pattern=CODE_PATTERN, min_length=8, max_length=8)]
    destination: HttpUrl = Field(repr=False)
    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)


class LinkStats(APIModel):
    code: Annotated[str, Field(pattern=CODE_PATTERN, min_length=8, max_length=8)]
    redirect_count: Annotated[StrictInt, Field(ge=0, le=MAX_COUNTER)]


class Health(APIModel):
    status: Literal["ok"]


class ErrorDetail(APIModel):
    code: str
    message: str


class ErrorResponse(APIModel):
    error: ErrorDetail
