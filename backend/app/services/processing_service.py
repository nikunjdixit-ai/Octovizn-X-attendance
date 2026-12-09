from typing import Any, Dict, Optional
from backend.app.cv.job_manager import JobManager, job_manager as _default_job_manager


class ProcessingService:
    def __init__(self, job_manager: Optional[JobManager] = None):
        self._job_manager = job_manager if job_manager is not None else _default_job_manager

    def start_file_job(self, class_name: str, video_path: str, registry_dir: str) -> str:
        return self._job_manager.start_file_job(
            class_name=class_name,
            video_path=video_path,
            registry_dir=registry_dir,
        )

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        return self._job_manager.get_job_status(job_id)

    def stop_job(self, job_id: str) -> Dict[str, Any]:
        return self._job_manager.stop_job(job_id)


processing_service = ProcessingService()
