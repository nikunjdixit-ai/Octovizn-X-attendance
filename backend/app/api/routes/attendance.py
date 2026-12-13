from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_current_active_user, get_db
from backend.app.db.models import User
from backend.app.schemas.attendance import (
    AttendanceSessionCreate,
    AttendanceSessionResponse,
    AttendanceSessionSummary,
    ClassAttendanceReportResponse,
    DashboardSummaryResponse,
    PersistFromJobRequest,
)
from backend.app.services import attendance_service
router = APIRouter()
@router.post(
    "/sessions",
    response_model=AttendanceSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_attendance_session(
    payload: AttendanceSessionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await attendance_service.create_attendance_session(db, payload, current_user)
@router.post(
    "/sessions/from-job/{job_id}",
    response_model=AttendanceSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def persist_attendance_from_job(
    job_id: str,
    payload: PersistFromJobRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await attendance_service.create_session_from_job(db, job_id, payload, current_user)
@router.get("/sessions", response_model=List[AttendanceSessionSummary])
async def list_attendance_sessions(
    class_id: Optional[int] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await attendance_service.list_sessions(
        db, class_id=class_id, limit=limit, offset=offset
    )
@router.get("/sessions/{session_id}", response_model=AttendanceSessionResponse)
async def get_attendance_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await attendance_service.get_session_or_404(db, session_id)
@router.get("/dashboard", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await attendance_service.get_dashboard_summary(db)
@router.get("/reports/class/{class_id}", response_model=ClassAttendanceReportResponse)
async def get_class_attendance_report(
    class_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await attendance_service.get_class_report(db, class_id)
