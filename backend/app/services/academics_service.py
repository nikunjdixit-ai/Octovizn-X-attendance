# academics_service placeholder (Backend Developer 1)
from typing import Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.db.models import Class, Student, User
from backend.app.schemas.academics import (
    ClassCreate,
    ClassUpdate,
    RosterStudentItem,
    StudentCreate,
    StudentUpdate,
)
async def list_classes(db: AsyncSession) -> List[Class]:
    result = await db.execute(select(Class).order_by(Class.name.asc()))
    return list(result.scalars().all())
async def get_class_or_404(db: AsyncSession, class_id: int, with_students: bool = False) -> Class:
    stmt = select(Class).where(Class.id == class_id)
    if with_students:
        stmt = stmt.options(selectinload(Class.students))
    result = await db.execute(stmt)
    classroom = result.scalar_one_or_none()
    if classroom is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class not found")
    return classroom
async def create_class(db: AsyncSession, payload: ClassCreate, current_user: User) -> Class:
    conditions = [Class.name == payload.name]
    if payload.code:
        conditions.append(Class.code == payload.code.strip())
    existing = await db.execute(select(Class).where(or_(*conditions)))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Class with this name or code already exists",
        )
    classroom = Class(
        name=payload.name,
        code=payload.code.strip() if payload.code else None,
        description=payload.description,
        registry_folder=payload.registry_folder,
        created_by=current_user.id,
    )
    db.add(classroom)
    await db.commit()
    await db.refresh(classroom)
    return classroom
async def update_class(db: AsyncSession, class_id: int, payload: ClassUpdate) -> Class:
    classroom = await get_class_or_404(db, class_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
        dup = await db.execute(
            select(Class).where(Class.name == updates["name"], Class.id != class_id)
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Class name already exists")
    if "code" in updates and updates["code"]:
        updates["code"] = updates["code"].strip()
        dup = await db.execute(
            select(Class).where(Class.code == updates["code"], Class.id != class_id)
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Class code already exists")
    for field, value in updates.items():
        setattr(classroom, field, value)
    await db.commit()
    await db.refresh(classroom)
    return classroom
async def delete_class(db: AsyncSession, class_id: int) -> None:
    classroom = await get_class_or_404(db, class_id)
    await db.delete(classroom)
    await db.commit()
async def get_classes_roster_map(db: AsyncSession) -> Dict[str, List[RosterStudentItem]]:
    result = await db.execute(
        select(Class).options(selectinload(Class.students)).order_by(Class.name.asc())
    )
    roster: Dict[str, List[RosterStudentItem]] = {}
    for classroom in result.scalars().all():
        active_students = sorted(
            (s for s in classroom.students if s.is_active),
            key=lambda s: s.name.lower(),
        )
        roster[classroom.name] = [
            RosterStudentItem(id=s.id, student_code=s.student_code, name=s.name)
            for s in active_students
        ]
    return roster
async def list_students(db: AsyncSession, class_id: Optional[int] = None) -> List[Student]:
    stmt = select(Student).order_by(Student.name.asc())
    if class_id is not None:
        stmt = stmt.where(Student.class_id == class_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
async def get_student_or_404(db: AsyncSession, student_id: int) -> Student:
    result = await db.execute(select(Student).where(Student.id == student_id))
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    return student
async def create_student(db: AsyncSession, payload: StudentCreate) -> Student:
    await get_class_or_404(db, payload.class_id)
    conditions = [Student.student_code == payload.student_code]
    normalized_email = payload.email.strip().lower() if payload.email else None
    if normalized_email:
        conditions.append(Student.email == normalized_email)
    existing = await db.execute(select(Student).where(or_(*conditions)))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student with this code or email already exists",
        )
    student = Student(
        student_code=payload.student_code,
        name=payload.name,
        email=normalized_email,
        class_id=payload.class_id,
        photo_dir=payload.photo_dir,
        is_active=payload.is_active,
    )
    db.add(student)
    await db.commit()
    await db.refresh(student)
    return student
async def update_student(db: AsyncSession, student_id: int, payload: StudentUpdate) -> Student:
    student = await get_student_or_404(db, student_id)
    updates = payload.model_dump(exclude_unset=True)
    if "class_id" in updates and updates["class_id"] is not None:
        await get_class_or_404(db, updates["class_id"])
    if "student_code" in updates and updates["student_code"] is not None:
        updates["student_code"] = updates["student_code"].strip()
        dup = await db.execute(
            select(Student).where(
                Student.student_code == updates["student_code"],
                Student.id != student_id,
            )
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student code already exists")

    if "email" in updates and updates["email"]:
        updates["email"] = updates["email"].strip().lower()
        dup = await db.execute(
            select(Student).where(Student.email == updates["email"], Student.id != student_id)
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student email already exists")
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
    for field, value in updates.items():
        setattr(student, field, value)
    await db.commit()
    await db.refresh(student)
    return student
async def delete_student(db: AsyncSession, student_id: int) -> None:
    student = await get_student_or_404(db, student_id)
    await db.delete(student)
    await db.commit()
