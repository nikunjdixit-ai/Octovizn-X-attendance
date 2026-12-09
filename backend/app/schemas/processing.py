from typing import List, Optional
from pydantic import BaseModel, Field


class StartJobRequest(BaseModel):
    class_name: str
    video_path: str
    registry_dir: str


class StartJobResponse(BaseModel):
    job_id: str


class StudentResult(BaseModel):
    name: str
    status: str
    confidence: float


class JobStatusResponse(BaseModel):
    status: str
    progress: float
    results: List[StudentResult] = Field(default_factory=list)
    error: Optional[str] = None
