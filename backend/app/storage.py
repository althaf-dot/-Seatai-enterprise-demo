from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    """Small filesystem job store for Phase 1.

    This deliberately keeps the storage boundary explicit so it can later be
    replaced by PostgreSQL + S3-compatible object storage without changing
    the recognition pipeline result schema.
    """

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.jobs_dir = self.data_dir / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def create_job(self, metadata: dict[str, Any]) -> dict[str, Any]:
        job_id = str(uuid.uuid4())
        job_dir = self.job_dir(job_id)
        (job_dir / "artifacts").mkdir(parents=True, exist_ok=False)
        now = utc_now()
        job = {
            "job_id": job_id,
            "status": "queued",
            "stage": "queued",
            "progress": 0,
            "created_at": now,
            "updated_at": now,
            "metadata": metadata,
            "diagnostics": [],
            "error": None,
        }
        self._write_json(job_dir / "job.json", job)
        return job

    def job_dir(self, job_id: str) -> Path:
        # Reject path traversal and non-UUID identifiers.
        try:
            parsed = uuid.UUID(job_id)
        except (ValueError, AttributeError) as exc:
            raise KeyError(job_id) from exc
        return self.jobs_dir / str(parsed)

    def source_path(self, job_id: str, extension: str) -> Path:
        return self.job_dir(job_id) / f"source{extension}"

    def artifact_dir(self, job_id: str) -> Path:
        path = self.job_dir(job_id) / "artifacts"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def get_job(self, job_id: str) -> dict[str, Any]:
        path = self.job_dir(job_id) / "job.json"
        if not path.exists():
            raise KeyError(job_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def update_job(self, job_id: str, **updates: Any) -> dict[str, Any]:
        with self._lock:
            job = self.get_job(job_id)
            job.update(updates)
            job["updated_at"] = utc_now()
            self._write_json(self.job_dir(job_id) / "job.json", job)
            return job

    def add_diagnostic(self, job_id: str, stage: str, message: str, details: dict[str, Any] | None = None) -> None:
        with self._lock:
            job = self.get_job(job_id)
            job.setdefault("diagnostics", []).append(
                {
                    "stage": stage,
                    "message": message,
                    "details": details or {},
                    "timestamp": utc_now(),
                }
            )
            job["updated_at"] = utc_now()
            self._write_json(self.job_dir(job_id) / "job.json", job)

    def write_result(self, job_id: str, result: dict[str, Any]) -> None:
        self._write_json(self.job_dir(job_id) / "result.json", result)

    def get_result(self, job_id: str) -> dict[str, Any]:
        path = self.job_dir(job_id) / "result.json"
        if not path.exists():
            raise KeyError(job_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def list_artifacts(self, job_id: str) -> list[dict[str, Any]]:
        artifact_dir = self.artifact_dir(job_id)
        artifacts = []
        for path in sorted(artifact_dir.iterdir()):
            if path.is_file():
                artifacts.append(
                    {
                        "name": path.name,
                        "size_bytes": path.stat().st_size,
                        "url": f"/api/v1/layout-jobs/{job_id}/artifacts/{path.name}",
                    }
                )
        return artifacts

    def artifact_path(self, job_id: str, name: str) -> Path:
        if Path(name).name != name or name in {"", ".", ".."}:
            raise KeyError(name)
        path = self.artifact_dir(job_id) / name
        if not path.is_file():
            raise KeyError(name)
        return path

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
