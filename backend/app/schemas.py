from datetime import datetime, timezone
from typing import Annotated, Literal
from pydantic import BaseModel, Field, PlainSerializer, field_validator

MAX_ID = 2**31 - 1  # larger ids overflow SQLite/PostgreSQL integers and would turn a bad request into a 500


def utc_iso(d: datetime) -> str:
    """The database stores naive UTC. Without a zone marker, JSON consumers (browsers, scripts) read it as LOCAL time."""
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


UTCDateTime = Annotated[datetime, PlainSerializer(utc_iso, return_type=str, when_used="json")]
BuildingId = Annotated[int, Field(ge=1, le=MAX_ID)]


class ReportIn(BaseModel):
    client_id: str = Field(min_length=16, max_length=128, description="Random anonymous device id generated in the browser")
    building_id: BuildingId
    category: str = Field(max_length=32)
    description: str = Field(min_length=10, max_length=500)
    location_detail: str | None = Field(default=None, max_length=80)

    @field_validator("description")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10:
            raise ValueError("description must be at least 10 characters")
        return v


class ConfirmIn(BaseModel):
    client_id: str = Field(min_length=16, max_length=128)
    kind: Literal["confirm", "resolved"] = "confirm"


class StatusIn(BaseModel):
    to: Literal["reported", "confirmed", "investigating", "resolved"]
    reason: str = Field(default="", max_length=200)


class IncidentOut(BaseModel):
    id: int
    building_id: int
    building_name: str
    category: str
    label: str
    service: str | None
    title: str
    severity: int
    status: str
    location_detail: str | None
    report_count: int
    confirm_count: int
    resolve_votes: int
    created_at: UTCDateTime
    updated_at: UTCDateTime
    last_activity_at: UTCDateTime
    resolved_at: UTCDateTime | None
    resolution_reason: str | None
    confirm_threshold: int
    resolve_threshold: int
    summary: dict


class ReportOut(BaseModel):
    id: int
    description: str
    location_detail: str | None
    created_at: UTCDateTime
    grouping_score: float | None
    grouping_explanation: str


class HistoryOut(BaseModel):
    from_status: str | None
    to_status: str
    actor: str
    reason: str
    created_at: UTCDateTime


class IncidentDetailOut(IncidentOut):
    reports: list[ReportOut]
    history: list[HistoryOut]
    alternatives: dict[str, list[dict]]


class ReportResultOut(BaseModel):
    report_id: int
    grouped: bool
    message: str
    grouping: dict
    incident: IncidentOut
