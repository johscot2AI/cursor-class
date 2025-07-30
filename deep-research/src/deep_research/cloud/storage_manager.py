"""
Cloud Storage Manager for Deep Research.

This module provides comprehensive Google Cloud Storage integration for uploading,
downloading, and managing research reports and data files.
"""

import asyncio
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from google.api_core import exceptions
from google.cloud import storage
from google.oauth2 import service_account

from ..config import Settings
from ..utils import get_logger, retry_with_backoff, sanitize_filename

logger = get_logger(__name__)


@dataclass
class UploadResult:
    """Result of a file upload operation."""

    success: bool
    local_path: str
    gcs_path: str
    gcs_url: str

    # Metadata
    file_size: Optional[int] = None
    content_type: Optional[str] = None
    upload_duration: Optional[float] = None

    # Error information
    error_message: Optional[str] = None
    error_type: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary format."""
        return {
            "success": self.success,
            "local_path": self.local_path,
            "gcs_path": self.gcs_path,
            "gcs_url": self.gcs_url,
            "file_size": self.file_size,
            "content_type": self.content_type,
            "upload_duration": self.upload_duration,
            "error_message": self.error_message,
            "error_type": self.error_type,
        }


class CloudStorageManager:
    """
    Google Cloud Storage manager for Deep Research.

    This class provides comprehensive cloud storage functionality including
    file uploads, downloads, listing, and management operations.
    """

    def __init__(self, config: Optional[Settings] = None):
        """
        Initialize the cloud storage manager.

        Args:
            config: Configuration object
        """
        self.config = config or Settings()
        self.logger = get_logger(__name__, component="cloud_storage")

        # Initialize GCS client
        self.client = None
        self.bucket = None

        if self.config.enable_cloud_storage:
            self._initialize_gcs_client()

        self.logger.info("CloudStorageManager initialized")

    def _initialize_gcs_client(self) -> None:
        """Initialize Google Cloud Storage client."""
        try:
            # Initialize with service account if provided
            if self.config.google_application_credentials:
                credentials = service_account.Credentials.from_service_account_file(
                    self.config.google_application_credentials
                )
                self.client = storage.Client(
                    credentials=credentials, project=self.config.gcs_project_id
                )
            else:
                # Use default credentials
                self.client = storage.Client(project=self.config.gcs_project_id)

            # Get bucket reference
            if self.config.gcs_bucket_name:
                self.bucket = self.client.bucket(self.config.gcs_bucket_name)

                # Verify bucket access
                if not self.bucket.exists():
                    self.logger.warning(
                        f"GCS bucket '{self.config.gcs_bucket_name}' does not exist"
                    )

            self.logger.info("GCS client initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize GCS client: {e}")
            self.client = None
            self.bucket = None

    @retry_with_backoff(max_attempts=3, base_delay=1.0)
    async def upload_file(
        self,
        local_path: Union[str, Path],
        gcs_path: str,
        content_type: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Upload a file to Google Cloud Storage.

        Args:
            local_path: Local file path
            gcs_path: GCS destination path
            content_type: MIME content type (auto-detected if not provided)
            metadata: Additional metadata for the file

        Returns:
            str: Public URL of the uploaded file

        Raises:
            Exception: If upload fails
        """
        if not self.bucket:
            raise ValueError("GCS bucket not initialized")

        local_path = Path(local_path)
        if not local_path.exists():
            raise FileNotFoundError(f"Local file not found: {local_path}")

        start_time = datetime.now()

        try:
            # Auto-detect content type if not provided
            if not content_type:
                content_type = self._get_content_type(local_path)

            # Create blob
            blob = self.bucket.blob(gcs_path)

            # Set metadata
            if metadata:
                blob.metadata = metadata

            # Upload file asynchronously
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: blob.upload_from_filename(
                    str(local_path), content_type=content_type
                ),
            )

            # Make blob publicly readable (optional)
            # blob.make_public()

            # Generate public URL
            public_url = f"gs://{self.config.gcs_bucket_name}/{gcs_path}"

            upload_duration = (datetime.now() - start_time).total_seconds()

            self.logger.info(
                f"File uploaded successfully to GCS",
                local_path=str(local_path),
                gcs_path=gcs_path,
                file_size=local_path.stat().st_size,
                duration=upload_duration,
            )

            return public_url

        except Exception as e:
            self.logger.error(f"Failed to upload file to GCS: {e}")
            raise

    async def upload_files_batch(
        self,
        file_mappings: List[Dict[str, str]],
        metadata: Optional[Dict[str, str]] = None,
    ) -> List[UploadResult]:
        """
        Upload multiple files in batch.

        Args:
            file_mappings: List of dicts with 'local_path' and 'gcs_path' keys
            metadata: Common metadata for all files

        Returns:
            List[UploadResult]: Results for each upload
        """
        semaphore = asyncio.Semaphore(self.config.max_concurrent_tasks)

        async def upload_with_semaphore(mapping: Dict[str, str]) -> UploadResult:
            async with semaphore:
                return await self._upload_file_with_result(
                    mapping["local_path"], mapping["gcs_path"], metadata=metadata
                )

        self.logger.info(f"Starting batch upload of {len(file_mappings)} files")

        # Execute all uploads concurrently
        results = await asyncio.gather(
            *[upload_with_semaphore(mapping) for mapping in file_mappings],
            return_exceptions=True,
        )

        # Process results and handle exceptions
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append(
                    UploadResult(
                        success=False,
                        local_path=file_mappings[i]["local_path"],
                        gcs_path=file_mappings[i]["gcs_path"],
                        gcs_url="",
                        error_message=str(result),
                        error_type=type(result).__name__,
                    )
                )
            else:
                processed_results.append(result)

        successful_uploads = sum(1 for r in processed_results if r.success)
        self.logger.info(
            f"Batch upload completed: {successful_uploads}/{len(file_mappings)} successful"
        )

        return processed_results

    async def _upload_file_with_result(
        self,
        local_path: str,
        gcs_path: str,
        metadata: Optional[Dict[str, str]] = None,
    ) -> UploadResult:
        """Upload file and return detailed result."""
        start_time = datetime.now()
        local_path_obj = Path(local_path)

        try:
            gcs_url = await self.upload_file(local_path, gcs_path, metadata=metadata)

            return UploadResult(
                success=True,
                local_path=local_path,
                gcs_path=gcs_path,
                gcs_url=gcs_url,
                file_size=(
                    local_path_obj.stat().st_size if local_path_obj.exists() else None
                ),
                content_type=self._get_content_type(local_path_obj),
                upload_duration=(datetime.now() - start_time).total_seconds(),
            )

        except Exception as e:
            return UploadResult(
                success=False,
                local_path=local_path,
                gcs_path=gcs_path,
                gcs_url="",
                error_message=str(e),
                error_type=type(e).__name__,
                upload_duration=(datetime.now() - start_time).total_seconds(),
            )

    @retry_with_backoff(max_attempts=3, base_delay=1.0)
    async def download_file(
        self,
        gcs_path: str,
        local_path: Union[str, Path],
        create_dirs: bool = True,
    ) -> bool:
        """
        Download a file from Google Cloud Storage.

        Args:
            gcs_path: GCS file path
            local_path: Local destination path
            create_dirs: Whether to create parent directories

        Returns:
            bool: True if download successful
        """
        if not self.bucket:
            raise ValueError("GCS bucket not initialized")

        local_path = Path(local_path)

        try:
            # Create parent directories if needed
            if create_dirs:
                local_path.parent.mkdir(parents=True, exist_ok=True)

            # Get blob
            blob = self.bucket.blob(gcs_path)

            if not blob.exists():
                raise FileNotFoundError(f"GCS file not found: {gcs_path}")

            # Download file asynchronously
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, lambda: blob.download_to_filename(str(local_path))
            )

            self.logger.info(f"File downloaded from GCS: {gcs_path} -> {local_path}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to download file from GCS: {e}")
            return False

    async def list_files(
        self,
        prefix: str = "",
        max_results: Optional[int] = None,
        include_metadata: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        List files in the GCS bucket.

        Args:
            prefix: File path prefix to filter by
            max_results: Maximum number of results
            include_metadata: Whether to include file metadata

        Returns:
            List[Dict[str, Any]]: List of file information
        """
        if not self.bucket:
            raise ValueError("GCS bucket not initialized")

        try:
            # List blobs asynchronously
            loop = asyncio.get_event_loop()
            blobs = await loop.run_in_executor(
                None,
                lambda: list(
                    self.bucket.list_blobs(prefix=prefix, max_results=max_results)
                ),
            )

            files = []
            for blob in blobs:
                file_info = {
                    "name": blob.name,
                    "size": blob.size,
                    "updated": blob.updated.isoformat() if blob.updated else None,
                    "content_type": blob.content_type,
                    "public_url": f"gs://{self.config.gcs_bucket_name}/{blob.name}",
                }

                if include_metadata and blob.metadata:
                    file_info["metadata"] = blob.metadata

                files.append(file_info)

            self.logger.info(f"Listed {len(files)} files with prefix '{prefix}'")
            return files

        except Exception as e:
            self.logger.error(f"Failed to list files in GCS: {e}")
            return []

    async def delete_file(self, gcs_path: str) -> bool:
        """
        Delete a file from Google Cloud Storage.

        Args:
            gcs_path: GCS file path

        Returns:
            bool: True if deletion successful
        """
        if not self.bucket:
            raise ValueError("GCS bucket not initialized")

        try:
            blob = self.bucket.blob(gcs_path)

            if not blob.exists():
                self.logger.warning(f"File not found for deletion: {gcs_path}")
                return False

            # Delete file asynchronously
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, blob.delete)

            self.logger.info(f"File deleted from GCS: {gcs_path}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to delete file from GCS: {e}")
            return False

    async def delete_files_batch(self, gcs_paths: List[str]) -> Dict[str, bool]:
        """
        Delete multiple files in batch.

        Args:
            gcs_paths: List of GCS file paths

        Returns:
            Dict[str, bool]: Results for each deletion (path -> success)
        """
        semaphore = asyncio.Semaphore(self.config.max_concurrent_tasks)

        async def delete_with_semaphore(gcs_path: str) -> Tuple[str, bool]:
            async with semaphore:
                success = await self.delete_file(gcs_path)
                return gcs_path, success

        # Execute all deletions concurrently
        results = await asyncio.gather(
            *[delete_with_semaphore(path) for path in gcs_paths], return_exceptions=True
        )

        # Process results
        deletion_results = {}
        for result in results:
            if isinstance(result, Exception):
                # Handle the case where we can't determine which path failed
                continue
            else:
                path, success = result
                deletion_results[path] = success

        return deletion_results

    def _get_content_type(self, file_path: Path) -> str:
        """Get MIME content type for a file."""
        import mimetypes

        content_type, _ = mimetypes.guess_type(str(file_path))

        if content_type:
            return content_type

        # Fallback based on file extension
        extension = file_path.suffix.lower()

        type_mapping = {
            ".md": "text/markdown",
            ".json": "application/json",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".csv": "text/csv",
            ".txt": "text/plain",
            ".pdf": "application/pdf",
            ".html": "text/html",
            ".xml": "application/xml",
        }

        return type_mapping.get(extension, "application/octet-stream")

    async def get_file_info(self, gcs_path: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a file in GCS.

        Args:
            gcs_path: GCS file path

        Returns:
            Optional[Dict[str, Any]]: File information or None if not found
        """
        if not self.bucket:
            return None

        try:
            blob = self.bucket.blob(gcs_path)

            if not blob.exists():
                return None

            # Reload blob to get latest metadata
            blob.reload()

            return {
                "name": blob.name,
                "size": blob.size,
                "created": blob.time_created.isoformat() if blob.time_created else None,
                "updated": blob.updated.isoformat() if blob.updated else None,
                "content_type": blob.content_type,
                "etag": blob.etag,
                "generation": blob.generation,
                "metadata": blob.metadata,
                "public_url": f"gs://{self.config.gcs_bucket_name}/{blob.name}",
            }

        except Exception as e:
            self.logger.error(f"Failed to get file info for {gcs_path}: {e}")
            return None

    async def create_signed_url(
        self,
        gcs_path: str,
        expiration_hours: int = 24,
        method: str = "GET",
    ) -> Optional[str]:
        """
        Create a signed URL for temporary access to a file.

        Args:
            gcs_path: GCS file path
            expiration_hours: Hours until URL expires
            method: HTTP method (GET, PUT, POST, DELETE)

        Returns:
            Optional[str]: Signed URL or None if failed
        """
        if not self.bucket:
            return None

        try:
            blob = self.bucket.blob(gcs_path)

            expiration = datetime.now() + timedelta(hours=expiration_hours)

            # Generate signed URL asynchronously
            loop = asyncio.get_event_loop()
            signed_url = await loop.run_in_executor(
                None,
                lambda: blob.generate_signed_url(
                    expiration=expiration, method=method, version="v4"
                ),
            )

            self.logger.info(
                f"Generated signed URL for {gcs_path} (expires in {expiration_hours}h)"
            )
            return signed_url

        except Exception as e:
            self.logger.error(f"Failed to create signed URL for {gcs_path}: {e}")
            return None

    async def cleanup_old_files(
        self,
        prefix: str = "",
        max_age_days: int = 30,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        """
        Clean up old files in the bucket.

        Args:
            prefix: File path prefix to filter by
            max_age_days: Maximum age in days before cleanup
            dry_run: If True, only list files that would be deleted

        Returns:
            Dict[str, Any]: Cleanup results
        """
        cutoff_date = datetime.now() - timedelta(days=max_age_days)

        # List all files
        files = await self.list_files(prefix=prefix, include_metadata=True)

        # Filter old files
        old_files = []
        for file_info in files:
            if file_info["updated"]:
                file_date = datetime.fromisoformat(
                    file_info["updated"].replace("Z", "+00:00")
                )
                if file_date < cutoff_date:
                    old_files.append(file_info["name"])

        results = {
            "total_files": len(files),
            "old_files_count": len(old_files),
            "old_files": old_files,
            "cutoff_date": cutoff_date.isoformat(),
            "dry_run": dry_run,
        }

        if not dry_run and old_files:
            # Actually delete the files
            deletion_results = await self.delete_files_batch(old_files)
            results["deletion_results"] = deletion_results
            results["deleted_count"] = sum(
                1 for success in deletion_results.values() if success
            )

        self.logger.info(
            f"Cleanup completed: {len(old_files)} old files found", **results
        )
        return results

    async def cleanup(self) -> None:
        """Clean up resources."""
        # Close any open connections if needed
        self.client = None
        self.bucket = None

        self.logger.info("CloudStorageManager cleanup completed")
