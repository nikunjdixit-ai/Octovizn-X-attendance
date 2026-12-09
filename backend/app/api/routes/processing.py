from pathlib import Path
from typing import Any, Dict, Optional
import uuid
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from backend.app.schemas.processing import (
    JobStatusResponse,
    StartJobRequest,
    StartJobResponse,
)
from backend.app.services.processing_service import processing_service

router = APIRouter()

BACKEND_DIR = Path(__file__).resolve().parents[3]
UPLOAD_PROCESSING_DIR = BACKEND_DIR / "uploads" / "processing"
REGISTRY_DIR = BACKEND_DIR / "uploads" / "registry"
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
UPLOAD_CHUNK_SIZE = 1024 * 1024


def _raise_if_job_not_found(res: Dict[str, Any]) -> Dict[str, Any]:
    if res.get("error") == "Job not found":
        raise HTTPException(status_code=404, detail="Job not found")
    return res


def _remove_file_if_exists(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


@router.post("/jobs", response_model=StartJobResponse)
def start_processing_job(req: StartJobRequest):
    try:
        job_id = processing_service.start_file_job(
            class_name=req.class_name,
            video_path=req.video_path,
            registry_dir=req.registry_dir
        )
        return {"job_id": job_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/jobs/upload", response_model=StartJobResponse)
def upload_and_start_processing_job(
    video: UploadFile = File(...),
    class_name: str = Form(...),
):
    target_path: Optional[Path] = None
    try:
        clean_class_name = class_name.strip()
        if not clean_class_name:
            raise HTTPException(status_code=422, detail="Classroom name is required.")

        raw_name = Path(video.filename or "").name
        ext = Path(raw_name).suffix.lower()
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported video format. Only MP4 and MOV files are allowed.",
            )

        UPLOAD_PROCESSING_DIR.mkdir(parents=True, exist_ok=True)
        target_path = UPLOAD_PROCESSING_DIR / f"{uuid.uuid4().hex}{ext}"

        total_bytes = 0
        with open(target_path, "wb") as out_file:
            while True:
                chunk = video.file.read(UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Video file exceeds the 2 GB size limit.",
                    )
                out_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded video file is empty.")

        job_id = processing_service.start_file_job(
            class_name=clean_class_name,
            video_path=str(target_path),
            registry_dir=str(REGISTRY_DIR),
        )
        return {"job_id": job_id}
    except HTTPException:
        if target_path is not None:
            _remove_file_if_exists(target_path)
        raise
    except Exception as e:
        if target_path is not None:
            _remove_file_if_exists(target_path)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        video.file.close()


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_processing_job(job_id: str):
    res = processing_service.get_job_status(job_id)
    return _raise_if_job_not_found(res)


@router.post("/jobs/{job_id}/stop", response_model=JobStatusResponse)
def stop_processing_job(job_id: str):
    res = processing_service.stop_job(job_id)
    return _raise_if_job_not_found(res)
