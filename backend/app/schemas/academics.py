from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
class StudentBase(BaseModel):
    student_code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    class_id: int
    photo_dir: Optional[str] = Field(default=None, max_length=255)
    is_active: bool = True
    @field_validator("student_code", "name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned
class StudentCreate(StudentBase):
    pass
class StudentUpdate(BaseModel):
    student_code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    class_id: Optional[int] = None
    photo_dir: Optional[str] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None
class StudentResponse(StudentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime
class RosterStudentItem(BaseModel):
    id: int
    student_code: str
    name: str
class ClassBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    code: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = None
    registry_folder: Optional[str] = Field(default=None, max_length=255)
    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Class name cannot be blank")
        return cleaned
class ClassCreate(ClassBase):
    pass
class ClassUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    code: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = None
    registry_folder: Optional[str] = Field(default=None, max_length=255)
class ClassResponse(ClassBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime
class ClassWithStudentsResponse(ClassResponse):
    students: List[StudentResponse] = Field(default_factory=list)
