"""Health-check endpoints.

Used by the React client, and later by load balancers and uptime monitors.
"""

from http import HTTPStatus

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.common import ApiResponse
from app.schemas.health import UP, HealthResponse
from app.services.health_service import HealthService

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=ApiResponse[HealthResponse], summary="Service and database status")
def health(response: Response, db: Session = Depends(get_db)) -> ApiResponse[HealthResponse]:
    """Return 200 when the service and the database are both reachable, and 503
    otherwise, so automated checks can rely on the status code alone.
    """
    result = HealthService(db).check()

    if result.status != UP:
        response.status_code = HTTPStatus.SERVICE_UNAVAILABLE

    return ApiResponse.ok(result, message="Service health retrieved")


@router.get("/ping", response_model=ApiResponse[str], summary="Liveness probe")
def ping() -> ApiResponse[str]:
    """Answer without touching the database.

    Useful for orchestrators that poll frequently.
    """
    return ApiResponse.ok("pong")
