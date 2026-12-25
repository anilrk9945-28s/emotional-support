"""Private file storage adapter.

Never exposes recordings, photographs, or generated videos via public static URLs.
All reads happen through authenticated backend routes with ownership verification.
Supports local private directory storage (dev) and S3-compatible configuration metadata.
"""
import os
import re
import uuid
from pathlib import Path
from typing import Optional
from flask import current_app


_SAFE_KEY_RE = re.compile(r"^[a-zA-Z0-9_\-/\.]+$")


def _sanitize_ext(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if re.match(r"^\.[a-z0-9]{1,8}$", ext):
        return ext
    return ".bin"


class PrivateStorageAdapter:
    def __init__(self, root_path: str, backend: str = "local"):
        self.root_path = Path(root_path).resolve()
        self.backend = backend
        self.root_path.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, storage_key: str) -> Path:
        if not storage_key or not _SAFE_KEY_RE.match(storage_key) or ".." in storage_key:
            raise ValueError("Invalid storage key")
        target = (self.root_path / storage_key.lstrip("/")).resolve()
        if self.root_path not in target.parents and target != self.root_path:
            raise ValueError("Storage path traversal blocked")
        return target

    def save_bytes(self, category: str, patient_id: str, filename: str, data: bytes) -> str:
        safe_cat = re.sub(r"[^a-z0-9_]", "", category.lower()) or "misc"
        safe_pid = re.sub(r"[^a-zA-Z0-9\-]", "", patient_id) or "shared"
        ext = _sanitize_ext(filename)
        key = f"{safe_cat}/{safe_pid}/{uuid.uuid4().hex}{ext}"
        target = self._resolve_safe(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def read_bytes(self, storage_key: str) -> Optional[bytes]:
        try:
            target = self._resolve_safe(storage_key)
        except ValueError:
            return None
        if not target.exists() or not target.is_file():
            return None
        return target.read_bytes()

    def get_absolute_path(self, storage_key: str) -> Optional[Path]:
        try:
            target = self._resolve_safe(storage_key)
        except ValueError:
            return None
        if not target.exists() or not target.is_file():
            return None
        return target

    def delete(self, storage_key: str) -> bool:
        if not storage_key:
            return False
        try:
            target = self._resolve_safe(storage_key)
        except ValueError:
            return False
        if target.exists() and target.is_file():
            target.unlink()
            return True
        return False

    def is_configured(self) -> bool:
        if self.backend == "local":
            return True
        return bool(
            current_app.config.get("S3_BUCKET_NAME")
            and current_app.config.get("S3_ACCESS_KEY_ID")
            and current_app.config.get("S3_SECRET_ACCESS_KEY")
        )


def get_storage() -> PrivateStorageAdapter:
    return PrivateStorageAdapter(
        root_path=current_app.config["LOCAL_STORAGE_PATH"],
        backend=current_app.config.get("STORAGE_BACKEND", "local"),
    )
