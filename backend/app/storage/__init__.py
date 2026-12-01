from functools import lru_cache
from app.storage.base import StorageBackend
from app.storage.local import LocalStorageBackend


@lru_cache(maxsize=1)
def get_storage_backend() -> StorageBackend:
    """Return default configured storage backend instance."""
    return LocalStorageBackend()


__all__ = ["StorageBackend", "LocalStorageBackend", "get_storage_backend"]
