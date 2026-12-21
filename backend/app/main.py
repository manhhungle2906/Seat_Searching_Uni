from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auth, bookings, demo, maintenance, resources, system

app = FastAPI(
    title="CampusReserve API",
    version="0.1.0",
    description="Distributed university resource booking platform - three campus PostgreSQL primaries with asynchronous streaming replicas.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(resources.router)
app.include_router(bookings.router)
app.include_router(maintenance.router)
app.include_router(system.router)
app.include_router(demo.router)


@app.get("/", tags=["root"])
def root():
    return {"service": "CampusReserve API", "docs": "/docs", "health": "/api/system/health"}
