import re
from typing import Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.db.models import AttendanceRecord, AttendanceSession, Class, Student, User
from backend.app.schemas.attendance import (
    AttendanceRecordInput,
    AttendanceRecordResponse,
    AttendanceSessionCreate,
    AttendanceSessionResponse,
    AttendanceSessionSummary,
    ClassAttendanceReportResponse,
    ClassDashboardStats,
    DashboardSummaryResponse,
    PersistFromJobRequest,
    StudentAttendanceReportItem,
)
from backend.app.services.processing_service import processing_service
_RTSP_CRED_RE = re.compile(r"^(rtsps?://[^:/@\s]+):[^@\s]*@", re.IGNORECASE)
def mask_source_name(source_name: Optional[str]) -> Optional[str]:
    if not source_name:
        return source_name
    return _RTSP_CRED_RE.sub(r"\1:****@", source_name.strip())
async def _resolve_class(
    db: AsyncSession,
    class_id: Optional[int],
    class_name: Optional[str],
) -> Class:
    stmt = select(Class).options(selectinload(Class.students))
    if class_id is not None:
        stmt = stmt.where(Class.id == class_id)
    elif class_name and class_name.strip():
        stmt = stmt.where(Class.name == class_name.strip())
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Either class_id or class_name is required",
        )
    result = await db.execute(stmt)
    classroom = result.scalar_one_or_none()
    if classroom is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
    return classroom
def _to_session_response(session: AttendanceSession, class_name: str) -> AttendanceSessionResponse:
    return AttendanceSessionResponse(
        id=session.id,
        job_id=session.job_id,
        class_id=session.class_id,
        class_name=class_name,
        operator_id=session.operator_id,
        operator_name=session.operator_name,
        source_type=session.source_type,
        source_name=session.source_name,
        status=session.status,
        session_date=session.session_date,
        created_at=session.created_at,
        records=[AttendanceRecordResponse.model_validate(r) for r in session.records],
    )
async def create_attendance_session(
    db: AsyncSession,
    payload: AttendanceSessionCreate,
    current_user: User,
) -> AttendanceSessionResponse:
    classroom = await _resolve_class(db, payload.class_id, payload.class_name)
    if payload.job_id:
        existing = await db.execute(
            select(AttendanceSession).where(AttendanceSession.job_id == payload.job_id)
        )
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Attendance session for this job_id already exists",
            )
    session = AttendanceSession(
        job_id=payload.job_id,
        class_id=classroom.id,
        operator_id=current_user.id,
        operator_name=(payload.operator_name or current_user.full_name).strip(),
        source_type=payload.source_type.strip().lower(),
        source_name=mask_source_name(payload.source_name),
        status="completed",
    )
    db.add(session)
    await db.flush()
    students_by_id: Dict[int, Student] = {s.id: s for s in classroom.students}
    students_by_name: Dict[str, Student] = {
        s.name.strip().lower(): s for s in classroom.students
    }
    seen_student_ids = set()
    records_to_add: List[AttendanceRecord] = []
    for item in payload.records:
        matched_student: Optional[Student] = None
        if item.student_id is not None:
            matched_student = students_by_id.get(item.student_id)
        if matched_student is None:
            matched_student = students_by_name.get(item.student_name.strip().lower())
        resolved_student_id = matched_student.id if matched_student else None
        if resolved_student_id is not None:
            if resolved_student_id in seen_student_ids:
                continue
            seen_student_ids.add(resolved_student_id)
        records_to_add.append(
            AttendanceRecord(
                session_id=session.id,
                student_id=resolved_student_id,
                student_name=matched_student.name if matched_student else item.student_name.strip(),
                status=item.status,
                confidence=round(float(item.confidence), 4),
            )
        )
    if payload.fill_absent:
        for student in classroom.students:
            if student.is_active and student.id not in seen_student_ids:
                records_to_add.append(
                    AttendanceRecord(
                        session_id=session.id,
                        student_id=student.id,
                        student_name=student.name,
                        status="absent",
                        confidence=0.0,
                    )
                )
    db.add_all(records_to_add)
    await db.commit()
    return await get_session_or_404(db, session.id)
async def create_session_from_job(
    db: AsyncSession,
    job_id: str,
    payload: PersistFromJobRequest,
    current_user: User,
) -> AttendanceSessionResponse:
    job_status = processing_service.get_job_status(job_id)
    if job_status.get("error") == "Job not found":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job_status.get("status") != "done":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job is not complete (current status: {job_status.get('status')})",
        )
    records = [
        AttendanceRecordInput(
            student_name=str(item.get("name", "Unknown")),
            status="present" if str(item.get("status", "")).lower() == "present" else "absent",
            confidence=float(item.get("confidence", 0.0)),
        )
        for item in job_status.get("results", [])
    ]
    create_payload = AttendanceSessionCreate(
        class_id=payload.class_id,
        class_name=payload.class_name,
        job_id=job_id,
        operator_name=payload.operator_name,
        source_type=payload.source_type,
        source_name=payload.source_name,
        fill_absent=payload.fill_absent,
        records=records,
    )
    return await create_attendance_session(db, create_payload, current_user)
async def list_sessions(
    db: AsyncSession,
    class_id: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[AttendanceSessionSummary]:
    stmt = (
        select(AttendanceSession)
        .options(
            selectinload(AttendanceSession.classroom),
            selectinload(AttendanceSession.records),
        )
        .order_by(AttendanceSession.session_date.desc(), AttendanceSession.id.desc())
        .offset(offset)
        .limit(limit)
    )
    if class_id is not None:
        stmt = stmt.where(AttendanceSession.class_id == class_id)
    result = await db.execute(stmt)
    summaries: List[AttendanceSessionSummary] = []
    for sess in result.scalars().all():
        present = sum(1 for r in sess.records if r.status == "present")
        absent = sum(1 for r in sess.records if r.status != "present")
        summaries.append(
            AttendanceSessionSummary(
                id=sess.id,
                job_id=sess.job_id,
                class_id=sess.class_id,
                class_name=sess.classroom.name if sess.classroom else "",
                operator_name=sess.operator_name,
                source_type=sess.source_type,
                source_name=sess.source_name,
                status=sess.status,
                present_count=present,
                absent_count=absent,
                total_count=present + absent,
                session_date=sess.session_date,
            )
        )
    return summaries
async def get_session_or_404(db: AsyncSession, session_id: int) -> AttendanceSessionResponse:
    result = await db.execute(
        select(AttendanceSession)
        .options(
            selectinload(AttendanceSession.classroom),
            selectinload(AttendanceSession.records),
        )
        .where(AttendanceSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attendance session not found",
        )
    class_name = session.classroom.name if session.classroom else ""
    return _to_session_response(session, class_name)
async def get_dashboard_summary(db: AsyncSession) -> DashboardSummaryResponse:
    classes_result = await db.execute(
        select(Class)
        .options(
            selectinload(Class.students),
            selectinload(Class.attendance_sessions).selectinload(AttendanceSession.records),
        )
        .order_by(Class.name.asc())
    )
    classes = list(classes_result.scalars().all())
    total_students = 0
    total_sessions = 0
    total_records = 0
    present_count = 0
    class_breakdown: List[ClassDashboardStats] = []
    for classroom in classes:
        student_count = len(classroom.students)
        sessions = classroom.attendance_sessions
        session_count = len(sessions)
        class_records = [rec for sess in sessions for rec in sess.records]
        class_present = sum(1 for rec in class_records if rec.status == "present")
        class_total = len(class_records)
        rate = round((class_present / class_total) * 100, 2) if class_total else 0.0
        total_students += student_count
        total_sessions += session_count
        total_records += class_total
        present_count += class_present
        class_breakdown.append(
            ClassDashboardStats(
                class_id=classroom.id,
                class_name=classroom.name,
                student_count=student_count,
                session_count=session_count,
                attendance_rate=rate,
            )
        )
    absent_count = total_records - present_count
    overall_rate = round((present_count / total_records) * 100, 2) if total_records else 0.0
    recent_sessions = await list_sessions(db, limit=10, offset=0)
    return DashboardSummaryResponse(
        total_classes=len(classes),
        total_students=total_students,
        total_sessions=total_sessions,
        total_records=total_records,
        present_count=present_count,
        absent_count=absent_count,
        overall_attendance_rate=overall_rate,
        class_breakdown=class_breakdown,
        recent_sessions=recent_sessions,
    )
async def get_class_report(db: AsyncSession, class_id: int) -> ClassAttendanceReportResponse:
    result = await db.execute(
        select(Class)
        .options(
            selectinload(Class.students).selectinload(Student.attendance_records),
            selectinload(Class.attendance_sessions),
        )
        .where(Class.id == class_id)
    )
    classroom = result.scalar_one_or_none()
    if classroom is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
    student_items: List[StudentAttendanceReportItem] = []
    for student in sorted(classroom.students, key=lambda s: s.name.lower()):
        present = sum(1 for rec in student.attendance_records if rec.status == "present")
        absent = sum(1 for rec in student.attendance_records if rec.status != "present")
        total = present + absent
        rate = round((present / total) * 100, 2) if total else 0.0
        student_items.append(
            StudentAttendanceReportItem(
                student_id=student.id,
                student_code=student.student_code,
                name=student.name,
                present_count=present,
                absent_count=absent,
                total_marked=total,
                attendance_rate=rate,
            )
        )
    return ClassAttendanceReportResponse(
        class_id=classroom.id,
        class_name=classroom.name,
        total_sessions=len(classroom.attendance_sessions),
        students=student_items,
    )
