from abc import ABC, abstractmethod


class StorageBackend(ABC):
    """Abstract storage backend interface supporting Local, S3, or GCS."""

    @abstractmethod
    async def save_file(self, content: bytes, destination_name: str) -> str:
        """
        Persist content bytes to storage destination.
        Returns the canonical storage URI (e.g. file:///... or s3://...).
        """
        pass

    @abstractmethod
    async def get_file(self, storage_uri: str) -> bytes:
        """Retrieve raw content bytes from storage URI."""
        pass

    @abstractmethod
    async def file_exists(self, storage_uri: str) -> bool:
        """Check if file exists at storage URI."""
        pass

    @abstractmethod
    async def delete_file(self, storage_uri: str) -> bool:
        """Delete file at storage URI."""
        pass
