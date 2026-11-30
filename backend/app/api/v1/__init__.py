"""Version 1 of the REST API."""

from fastapi import APIRouter

from app.api.v1 import (
    fire_stations,
    health,
    location,
    route,
    station_map,
    station_nearby,
)

router = APIRouter()
router.include_router(health.router)
# The nearby search and the map first: all three mount /fire-stations, and the
# static /nearby and /map paths must be matched before the /{station_id}
# parameter route can swallow them.
router.include_router(station_map.router)
router.include_router(station_nearby.router)
router.include_router(fire_stations.router)
router.include_router(location.router)
router.include_router(route.router)

__all__ = ["router"]
