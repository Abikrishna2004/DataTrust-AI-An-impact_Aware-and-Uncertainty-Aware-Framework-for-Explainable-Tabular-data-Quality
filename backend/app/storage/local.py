import os
from pathlib import Path
from urllib.parse import unquote, urlparse
from app.storage.base import StorageBackend


class LocalStorageBackend(StorageBackend):
    """Local filesystem storage backend for development and on-premise deployments."""

    def __init__(self, base_directory: str | None = None) -> None:
        self.base_dir = Path(base_directory or os.getenv("STORAGE_LOCAL_DIR", ".data/storage")).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _uri_to_path(self, storage_uri: str) -> Path:
        """Convert file:// URI or raw path to absolute Path."""
        if storage_uri.startswith("file://"):
            parsed = urlparse(storage_uri)
            # On Windows urlparse("file:///C:/path") -> parsed.path is "/C:/path"
            path_str = unquote(parsed.path)
            if os.name == "nt" and path_str.startswith("/") and len(path_str) > 2 and path_str[2] == ":":
                path_str = path_str[1:]
            return Path(path_str).resolve()
        return Path(storage_uri).resolve()

    async def save_file(self, content: bytes, destination_name: str) -> str:
        """Save file under base_dir/destination_name."""
        target_path = (self.base_dir / destination_name).resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)

        target_path.write_bytes(content)
        # Format as file URI with forward slashes
        norm_path = str(target_path).replace("\\", "/")
        if not norm_path.startswith("/"):
            norm_path = f"/{norm_path}"
        return f"file://{norm_path}"

    async def get_file(self, storage_uri: str) -> bytes:
        """Read file bytes from local storage URI."""
        path = self._uri_to_path(storage_uri)
        if not path.exists():
            raise FileNotFoundError(f"Storage file not found at {storage_uri}")
        return path.read_bytes()

    async def file_exists(self, storage_uri: str) -> bool:
        """Verify existence of file at URI."""
        path = self._uri_to_path(storage_uri)
        return path.exists()

    async def delete_file(self, storage_uri: str) -> bool:
        """Remove file from local storage."""
        path = self._uri_to_path(storage_uri)
        if path.exists():
            path.unlink()
            return True
        return False
