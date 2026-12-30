"""Агрегатор усіх маршрутизаторів версії API v1."""

from Task2.VivariumSync.app.api.v1.routers import alerts, auth, commands, devices, health, iot, observations, profiles, summaries, telemetry, terrariums, users
from fastapi import APIRouter

from Task2.VivariumSync.app.api.v1.routers import (
    admin,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(terrariums.router)
api_v1_router.include_router(profiles.router)
api_v1_router.include_router(devices.router)
api_v1_router.include_router(iot.router)
api_v1_router.include_router(telemetry.router)
api_v1_router.include_router(commands.router)
api_v1_router.include_router(observations.router)
api_v1_router.include_router(alerts.router)
api_v1_router.include_router(summaries.router)
api_v1_router.include_router(admin.router)