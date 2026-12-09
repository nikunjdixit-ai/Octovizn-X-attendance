from pathlib import Path
from unittest.mock import MagicMock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.app.api.routes import processing as processing_routes
from backend.app.api.routes.processing import router as processing_router
from backend.app.cv.job_manager import job_manager
from backend.app.services.processing_service import ProcessingService, processing_service


def _create_test_client() -> TestClient:
    test_app = FastAPI()
    test_app.include_router(processing_router)
    return TestClient(test_app)


def test_start_processing_job_success():
    client = _create_test_client()

    with patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.start_file_job.return_value = "job-123"
        response = client.post(
            "/jobs",
            json={
                "class_name": "Class A",
                "video_path": "videos/lecture.mp4",
                "registry_dir": "uploads/registry",
            },
        )

    assert response.status_code == 200
    assert response.json() == {"job_id": "job-123"}
    mock_service.start_file_job.assert_called_once_with(
        class_name="Class A",
        video_path="videos/lecture.mp4",
        registry_dir="uploads/registry",
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "running", "progress": 0.5, "results": [], "error": None},
        {
            "status": "done",
            "progress": 1.0,
            "results": [{"name": "Aditi Sharma", "status": "present", "confidence": 0.91}],
            "error": None,
        },
        {"status": "failed", "progress": 0.0, "results": [], "error": "Weights missing"},
    ],
)
def test_get_processing_job_status_success(payload):
    client = _create_test_client()

    with patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.get_job_status.return_value = payload
        response = client.get("/jobs/job-123")

    assert response.status_code == 200
    assert response.json() == payload
    mock_service.get_job_status.assert_called_once_with("job-123")


def test_stop_processing_job_success():
    client = _create_test_client()
    payload = {"status": "stopped", "progress": 0.0, "results": [], "error": None}

    with patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.stop_job.return_value = payload
        response = client.post("/jobs/job-123/stop")

    assert response.status_code == 200
    assert response.json() == payload
    mock_service.stop_job.assert_called_once_with("job-123")


def test_unknown_job_id_for_status_and_stop_returns_404():
    client = _create_test_client()

    with patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.get_job_status.return_value = {"error": "Job not found"}
        mock_service.stop_job.return_value = {"error": "Job not found"}

        status_resp = client.get("/jobs/missing-id")
        stop_resp = client.post("/jobs/missing-id/stop")

    assert status_resp.status_code == 404
    assert status_resp.json() == {"detail": "Job not found"}
    assert stop_resp.status_code == 404
    assert stop_resp.json() == {"detail": "Job not found"}


def test_start_processing_job_startup_exception_returns_500():
    client = _create_test_client()

    with patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.start_file_job.side_effect = RuntimeError("Failed to start pipeline: Weights missing")
        response = client.post(
            "/jobs",
            json={
                "class_name": "Class A",
                "video_path": "videos/lecture.mp4",
                "registry_dir": "uploads/registry",
            },
        )

    assert response.status_code == 500
    assert response.json() == {"detail": "Failed to start pipeline: Weights missing"}


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"class_name": "Class A"},
        {"class_name": "Class A", "video_path": 123, "registry_dir": "uploads/registry"},
    ],
)
def test_start_processing_job_invalid_payload_returns_422(invalid_payload):
    client = _create_test_client()

    with patch("backend.app.api.routes.processing.processing_service") as mock_service:
        response = client.post("/jobs", json=invalid_payload)

    assert response.status_code == 422
    mock_service.start_file_job.assert_not_called()


def test_start_file_job_delegation_and_return_value():
    mock_manager = MagicMock()
    mock_manager.start_file_job.return_value = "job-123"
    service = ProcessingService(job_manager=mock_manager)

    result = service.start_file_job("Class A", "videos/class_a.mp4", "uploads/registry")

    mock_manager.start_file_job.assert_called_once_with(
        class_name="Class A",
        video_path="videos/class_a.mp4",
        registry_dir="uploads/registry",
    )
    assert result == "job-123"


def test_get_job_status_delegation_and_return_value_preservation():
    mock_manager = MagicMock()
    expected = {
        "status": "done",
        "progress": 1.0,
        "results": [{"name": "Aditi Sharma", "status": "present", "confidence": 0.92}],
        "error": None,
    }
    mock_manager.get_job_status.return_value = expected
    service = ProcessingService(mock_manager)

    result = service.get_job_status("job-123")

    mock_manager.get_job_status.assert_called_once_with("job-123")
    assert result is expected


def test_stop_job_delegation_and_return_value_preservation():
    mock_manager = MagicMock()
    expected = {
        "status": "stopped",
        "progress": 0.0,
        "results": [],
        "error": None,
    }
    mock_manager.stop_job.return_value = expected
    service = ProcessingService(mock_manager)

    result = service.stop_job("job-123")

    mock_manager.stop_job.assert_called_once_with("job-123")
    assert result is expected


def test_unknown_job_return_value_preservation():
    mock_manager = MagicMock()
    not_found = {"error": "Job not found"}
    mock_manager.get_job_status.return_value = not_found
    mock_manager.stop_job.return_value = not_found
    service = ProcessingService(mock_manager)

    assert service.get_job_status("missing-id") is not_found
    assert service.stop_job("missing-id") is not_found


def test_exception_propagation():
    mock_manager = MagicMock()
    start_exc = RuntimeError("Failed to start pipeline")
    status_exc = ValueError("Status lookup failed")
    stop_exc = OSError("Stop failed")

    mock_manager.start_file_job.side_effect = start_exc
    mock_manager.get_job_status.side_effect = status_exc
    mock_manager.stop_job.side_effect = stop_exc
    service = ProcessingService(mock_manager)

    with pytest.raises(RuntimeError) as start_info:
        service.start_file_job("Class A", "bad.mp4", "registry/")
    assert start_info.value is start_exc

    with pytest.raises(ValueError) as status_info:
        service.get_job_status("job-123")
    assert status_info.value is status_exc

    with pytest.raises(OSError) as stop_info:
        service.stop_job("job-123")
    assert stop_info.value is stop_exc


def test_default_processing_service_instance():
    assert isinstance(processing_service, ProcessingService)
    assert processing_service._job_manager is job_manager


def test_upload_paths_and_size_limit_defaults():
    assert processing_routes.UPLOAD_PROCESSING_DIR.parts[-3:] == ("backend", "uploads", "processing")
    assert processing_routes.REGISTRY_DIR.parts[-3:] == ("backend", "uploads", "registry")
    assert processing_routes.MAX_UPLOAD_BYTES == 2 * 1024 * 1024 * 1024


def test_upload_mp4_and_create_job_success(tmp_path):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"
    payload = b"fake-mp4-video-bytes"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch.object(processing_routes, "UPLOAD_CHUNK_SIZE", 4), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.start_file_job.return_value = "upload-job-1"
        response = client.post(
            "/jobs/upload",
            files={"video": ("../../lecture.mp4", payload, "video/mp4")},
            data={"class_name": "  Class A  "},
        )

    assert response.status_code == 200
    assert response.json() == {"job_id": "upload-job-1"}
    mock_service.start_file_job.assert_called_once()
    kwargs = mock_service.start_file_job.call_args.kwargs
    saved_path = Path(kwargs["video_path"])
    assert kwargs["class_name"] == "Class A"
    assert kwargs["registry_dir"] == str(processing_routes.REGISTRY_DIR)
    assert saved_path.parent == upload_dir
    assert saved_path.name != "lecture.mp4"
    assert saved_path.suffix == ".mp4"
    assert saved_path.read_bytes() == payload


def test_upload_mov_success(tmp_path):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"
    payload = b"fake-mov-bytes"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.start_file_job.return_value = "upload-job-2"
        response = client.post(
            "/jobs/upload",
            files={"video": ("CLIP.MOV", payload, "video/quicktime")},
            data={"class_name": "Class B"},
        )

    assert response.status_code == 200
    assert response.json() == {"job_id": "upload-job-2"}
    saved_path = Path(mock_service.start_file_job.call_args.kwargs["video_path"])
    assert saved_path.parent == upload_dir
    assert saved_path.suffix == ".mov"
    assert saved_path.read_bytes() == payload


@pytest.mark.parametrize(
    "filename,content_type",
    [
        ("clip.avi", "video/x-msvideo"),
        ("malware.exe", "application/octet-stream"),
        ("noext", "application/octet-stream"),
    ],
)
def test_upload_unsupported_extension_returns_400(tmp_path, filename, content_type):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        response = client.post(
            "/jobs/upload",
            files={"video": (filename, b"data", content_type)},
            data={"class_name": "Class A"},
        )

    assert response.status_code == 400
    mock_service.start_file_job.assert_not_called()
    assert not upload_dir.exists()


def test_upload_empty_video_returns_400_and_cleans_up(tmp_path):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        response = client.post(
            "/jobs/upload",
            files={"video": ("empty.mp4", b"", "video/mp4")},
            data={"class_name": "Class A"},
        )

    assert response.status_code == 400
    mock_service.start_file_job.assert_not_called()
    assert list(upload_dir.iterdir()) == []


def test_upload_oversized_file_returns_413_and_cleans_up(tmp_path):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch.object(processing_routes, "MAX_UPLOAD_BYTES", 10), \
         patch.object(processing_routes, "UPLOAD_CHUNK_SIZE", 4), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        response = client.post(
            "/jobs/upload",
            files={"video": ("large.mp4", b"0123456789abcdef", "video/mp4")},
            data={"class_name": "Class A"},
        )

    assert response.status_code == 413
    mock_service.start_file_job.assert_not_called()
    assert list(upload_dir.iterdir()) == []


def test_upload_startup_failure_cleans_up_saved_file(tmp_path):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.start_file_job.side_effect = RuntimeError("Registry missing")
        response = client.post(
            "/jobs/upload",
            files={"video": ("clip.mp4", b"video-bytes", "video/mp4")},
            data={"class_name": "Class A"},
        )

    assert response.status_code == 500
    assert response.json() == {"detail": "Registry missing"}
    assert list(upload_dir.iterdir()) == []


@pytest.mark.parametrize(
    "form_data",
    [
        {},
        {"class_name": ""},
        {"class_name": "   "},
    ],
)
def test_upload_invalid_or_missing_class_name(tmp_path, form_data):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        response = client.post(
            "/jobs/upload",
            files={"video": ("clip.mp4", b"video-bytes", "video/mp4")},
            data=form_data,
        )

    assert response.status_code == 422
    mock_service.start_file_job.assert_not_called()
    assert not upload_dir.exists()


def test_upload_then_status_and_stop_flow(tmp_path):
    client = _create_test_client()
    upload_dir = tmp_path / "processing"

    with patch.object(processing_routes, "UPLOAD_PROCESSING_DIR", upload_dir), \
         patch("backend.app.api.routes.processing.processing_service") as mock_service:
        mock_service.start_file_job.return_value = "job-flow-1"
        mock_service.get_job_status.return_value = {
            "status": "running",
            "progress": 0.5,
            "results": [],
            "error": None,
        }
        mock_service.stop_job.return_value = {
            "status": "stopped",
            "progress": 0.0,
            "results": [],
            "error": None,
        }

        upload_resp = client.post(
            "/jobs/upload",
            files={"video": ("clip.mp4", b"video-bytes", "video/mp4")},
            data={"class_name": "Class A"},
        )
        status_resp = client.get("/jobs/job-flow-1")
        stop_resp = client.post("/jobs/job-flow-1/stop")

    assert upload_resp.status_code == 200
    assert upload_resp.json() == {"job_id": "job-flow-1"}
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "running"
    assert stop_resp.status_code == 200
    assert stop_resp.json()["status"] == "stopped"
