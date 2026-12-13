
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_current_active_user, get_db
from backend.app.db.models import User
from backend.app.schemas.academics import (
    ClassCreate,
    ClassResponse,
    ClassUpdate,
    ClassWithStudentsResponse,
    RosterStudentItem,
    StudentCreate,
    StudentResponse,
    StudentUpdate,
)
from backend.app.services import academics_service
router = APIRouter()
@router.get("/classes", response_model=List[ClassResponse])
async def list_classes(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.list_classes(db)
@router.get("/classes/roster", response_model=Dict[str, List[RosterStudentItem]])
async def get_classes_roster(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.get_classes_roster_map(db)
@router.post("/classes", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
async def create_class(
    payload: ClassCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await academics_service.create_class(db, payload, current_user)
@router.get("/classes/{class_id}", response_model=ClassWithStudentsResponse)
async def get_class(
    class_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.get_class_or_404(db, class_id, with_students=True)
@router.patch("/classes/{class_id}", response_model=ClassResponse)
async def update_class(
    class_id: int,
    payload: ClassUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.update_class(db, class_id, payload)
@router.delete("/classes/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_class(
    class_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    await academics_service.delete_class(db, class_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
@router.get("/students", response_model=List[StudentResponse])
async def list_students(
    class_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.list_students(db, class_id=class_id)
@router.post("/students", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
async def create_student(
    payload: StudentCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.create_student(db, payload)
@router.get("/students/{student_id}", response_model=StudentResponse)
async def get_student(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.get_student_or_404(db, student_id)
@router.patch("/students/{student_id}", response_model=StudentResponse)
async def update_student(
    student_id: int,
    payload: StudentUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return await academics_service.update_student(db, student_id, payload)
@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    await academics_service.delete_student(db, student_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
