
from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field
class AttendanceRecordInput(BaseModel):
    student_id: Optional[int] = None
    student_name: str = Field(..., min_length=1, max_length=150)
    status: Literal["present", "absent"] = "absent"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
class AttendanceSessionCreate(BaseModel):
    class_id: Optional[int] = None
    class_name: Optional[str] = None
    job_id: Optional[str] = None
    operator_name: Optional[str] = None
    source_type: str = Field(default="mp4", max_length=32)
    source_name: Optional[str] = Field(default=None, max_length=500)
    fill_absent: bool = True
    records: List[AttendanceRecordInput] = Field(default_factory=list)
class PersistFromJobRequest(BaseModel):
    class_id: Optional[int] = None
    class_name: Optional[str] = None
    operator_name: Optional[str] = None
    source_type: str = Field(default="mp4", max_length=32)
    source_name: Optional[str] = Field(default=None, max_length=500)
    fill_absent: bool = True
class AttendanceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: int
    student_id: Optional[int] = None
    student_name: str
    status: str
    confidence: float
    marked_at: datetime
class AttendanceSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: Optional[str] = None
    class_id: int
    class_name: Optional[str] = None
    operator_id: Optional[int] = None
    operator_name: Optional[str] = None
    source_type: str
    source_name: Optional[str] = None
    status: str
    session_date: datetime
    created_at: datetime
    records: List[AttendanceRecordResponse] = Field(default_factory=list)
class AttendanceSessionSummary(BaseModel):
    id: int
    job_id: Optional[str] = None
    class_id: int
    class_name: str
    operator_name: Optional[str] = None
    source_type: str
    source_name: Optional[str] = None
    status: str
    present_count: int
    absent_count: int
    total_count: int
    session_date: datetime
class ClassDashboardStats(BaseModel):
    class_id: int
    class_name: str
    student_count: int
    session_count: int
    attendance_rate: float
class DashboardSummaryResponse(BaseModel):
    total_classes: int
    total_students: int
    total_sessions: int
    total_records: int
    present_count: int
    absent_count: int
    overall_attendance_rate: float
    class_breakdown: List[ClassDashboardStats] = Field(default_factory=list)
    recent_sessions: List[AttendanceSessionSummary] = Field(default_factory=list)
class StudentAttendanceReportItem(BaseModel):
    student_id: int
    student_code: str
    name: str
    present_count: int
    absent_count: int
    total_marked: int
    attendance_rate: float
class ClassAttendanceReportResponse(BaseModel):
    class_id: int
    class_name: str
    total_sessions: int
    students: List[StudentAttendanceReportItem] = Field(default_factory=list)
