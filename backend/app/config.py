from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    postgres_superuser: str = "postgres"
    postgres_superuser_password: str = ""
    app_db_user: str = "campusreserve"
    app_db_password: str = ""
    replication_user: str = "replicator"
    replication_password: str = ""
    auth_db_name: str = "campusreserve_auth"

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120

    # Host used for the database containers. "localhost" for a backend running
    # directly on the host; the compose service names are used inside Docker.
    db_host: str = "helsinki-primary" if Path("/.dockerenv").exists() else "localhost"
    auth_db_host: Optional[str] = "auth-db" if Path("/.dockerenv").exists() else None
    # When set (Docker network), every database listens on 5432.
    db_port_override: Optional[int] = None
    db_connect_timeout: int = 3

    @property
    def db_password(self) -> str:
        return self.app_db_password or self.postgres_superuser_password

    @property
    def db_user(self) -> str:
        return self.app_db_user or self.postgres_superuser


@dataclass(frozen=True)
class Campus:
    campus_id: int
    key: str
    name: str
    city: str
    university: str
    database: str
    primary_port: int
    replica_port: Optional[int]
    replicated: bool = True

    @property
    def primary_host(self) -> str:
        return f"{self.key}-primary"

    @property
    def replica_host(self) -> str:
        return f"{self.key}-replica"


# Ten Finnish higher-education institutions, each with one campus database.
# Every campus database is horizontally partitioned and physically separate.
# The three reference campuses also run an asynchronous streaming replica;
# the other seven run as standalone primaries (see README / ARCHITECTURE).
_CAMPI_SPEC = [
    # (key, city, university, replicated)
    ("helsinki", "Helsinki", "University of Helsinki", True),
    ("tampere", "Tampere", "Tampere University", True),
    ("turku", "Turku", "University of Turku", True),
    ("aalto", "Espoo", "Aalto University", False),
    ("jyvaskyla", "Jyväskylä", "University of Jyväskylä", False),
    ("oulu", "Oulu", "University of Oulu", False),
    ("lappeenranta", "Lappeenranta", "LUT University", False),
    ("vaasa", "Vaasa", "University of Vaasa", False),
    ("joensuu", "Joensuu", "University of Eastern Finland", False),
    ("rovaniemi", "Rovaniemi", "Lapland University of Applied Sciences", False),
]

CAMPUSES: List[Campus] = [
    Campus(
        campus_id=i + 1,
        key=key,
        name=f"{city} Campus",
        city=city,
        university=university,
        database=f"campus_{key}",
        primary_port=5541 + 2 * i,
        replica_port=5542 + 2 * i if replicated else None,
        replicated=replicated,
    )
    for i, (key, city, university, replicated) in enumerate(_CAMPI_SPEC)
]

CAMPUS_BY_ID: Dict[int, Campus] = {c.campus_id: c for c in CAMPUSES}
CAMPUS_BY_KEY: Dict[str, Campus] = {c.key: c for c in CAMPUSES}


@lru_cache
def get_settings() -> Settings:
    return Settings()


def campus_from_ref(ref: str) -> tuple:
    """Parse a ``campus:id`` reference such as ``helsinki:12``.

    Returns (Campus, int). Raises ValueError for malformed references.
    """
    if ":" not in ref:
        raise ValueError("Identifier must use the 'campus:id' format")
    key, _, raw_id = ref.partition(":")
    campus = CAMPUS_BY_KEY.get(key)
    if campus is None:
        raise ValueError(f"Unknown campus '{key}'")
    try:
        entity_id = int(raw_id)
    except ValueError:
        raise ValueError(f"Invalid numeric id '{raw_id}'")
    return campus, entity_id
