"""Pydantic request/response schemas."""
from __future__ import annotations

import datetime as dt
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    """Public self-registration. Privileged roles are never accepted here."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    home_campus_id: int = 1


class StaffCreateRequest(BaseModel):
    """Staff creation, admin only. This is where privileged roles are granted."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: str
    home_campus_id: int = 1

    @field_validator("role")
    @classmethod
    def valid_role(cls, v: str) -> str:
        if v not in ("student", "lecturer", "scheduler", "admin"):
            raise ValueError("role must be student, lecturer, scheduler or admin")
        return v


class UserOut(BaseModel):
    user_id: int
    full_name: str
    university_email: str
    role: str
    home_campus_id: int
    is_active: bool

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CampusOut(BaseModel):
    campus_id: int
    key: str
    campus_name: str
    city: str
    university_name: str
    replicated: bool = True


class ResourceCreate(BaseModel):
    resource_type_id: int
    resource_name: str = Field(min_length=2, max_length=150)
    description: str = ""
    capacity: int = Field(default=0, ge=0)
    location: str = ""
    status: str = "available"


class ResourceUpdate(BaseModel):
    resource_name: Optional[str] = None
    description: Optional[str] = None
    capacity: Optional[int] = Field(default=None, ge=0)
    location: Optional[str] = None
    status: Optional[str] = None


class ResourceOut(BaseModel):
    resource_id: int
    campus_id: int
    resource_type_id: int
    resource_name: str
    description: str
    capacity: int
    location: str
    status: str
    campus_key: str
    campus_name: str

    model_config = {"from_attributes": True}


class ResourceSearchOut(BaseModel):
    results: List[ResourceOut]
    searched_campuses: int
    failed_campuses: List[str] = []
    partial_failure: bool = False


class ReservationCreate(BaseModel):
    resource_ref: str  # "helsinki:12"
    reservation_date: dt.date
    start_time: dt.time
    end_time: dt.time
    purpose: str = ""
    expected_attendees: int = Field(default=0, ge=0)

    @field_validator("end_time")
    @classmethod
    def end_after_start(cls, v, info):
        start = info.data.get("start_time")
        if start and v <= start:
            raise ValueError("end_time must be after start_time")
        return v


class ReservationOut(BaseModel):
    reservation_id: int
    user_id: int
    resource_id: int
    campus_id: int
    reservation_date: dt.date
    start_time: dt.time
    end_time: dt.time
    status: str
    purpose: str
    expected_attendees: int = 0
    campus_key: str

    model_config = {"from_attributes": True}


class BookingRequestCreate(BaseModel):
    resource_ref: str
    requested_date: dt.date
    start_time: dt.time
    end_time: dt.time
    purpose: str = ""
    expected_attendees: int = Field(default=0, ge=0)

    @field_validator("end_time")
    @classmethod
    def end_after_start(cls, v, info):
        start = info.data.get("start_time")
        if start and v <= start:
            raise ValueError("end_time must be after start_time")
        return v


class BookingRequestOut(BaseModel):
    request_id: int
    user_id: int
    resource_id: int
    campus_id: int
    requested_date: dt.date
    start_time: dt.time
    end_time: dt.time
    purpose: str
    status: str
    expected_attendees: int = 0
    priority: str = "low"
    reviewed_by: Optional[int]
    campus_key: str

    model_config = {"from_attributes": True}


class MaintenanceCreate(BaseModel):
    resource_ref: str
    start_date: dt.date
    end_date: dt.date
    description: str = ""
    status: str = "scheduled"


class MaintenanceOut(BaseModel):
    maintenance_id: int
    resource_id: int
    campus_id: int
    start_date: dt.date
    end_date: dt.date
    description: str
    status: str
    campus_key: str

    model_config = {"from_attributes": True}


# ------------------------------------------------- list envelopes (declared last
# because they reference the Out models above)


class ReservationListOut(BaseModel):
    results: List[ReservationOut]
    searched_campuses: int
    failed_campuses: List[str] = []
    partial_failure: bool = False


class BookingRequestListOut(BaseModel):
    results: List[BookingRequestOut]
    searched_campuses: int
    failed_campuses: List[str] = []
    partial_failure: bool = False


class MaintenanceListOut(BaseModel):
    results: List[MaintenanceOut]
    searched_campuses: int
    failed_campuses: List[str] = []
    partial_failure: bool = False
