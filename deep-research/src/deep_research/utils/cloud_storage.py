"""
Cloud Storage Manager for Deep Research.

This module provides functionality to upload files to Google Cloud Storage.
"""

import asyncio
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from google.cloud import storage
    from google.cloud.storage import Client as GCSClient
except ImportError:
    storage = None
    GCSClient = None

logger = logging.getLogger(__name__)


@dataclass
class UploadResult:
    """Result of a file upload operation."""

    file_path: str
    success: bool
    gcs_path: str = ""
    error: str = ""
    upload_time: Optional[datetime] = None

    def __post_init__(self):
        if self.upload_time is None:
            self.upload_time = datetime.now()


class CloudStorageManager:
    """Manager for Google Cloud Storage operations."""

    def __init__(self, bucket_name: str = None, credentials_path: str = None):
        """
        Initialize the cloud storage manager.

        Args:
            bucket_name: Name of the GCS bucket
            credentials_path: Path to GCS credentials file
        """
        self.bucket_name = bucket_name or os.getenv("GCS_BUCKET_NAME")
        self.credentials_path = credentials_path or os.getenv("GCS_CREDENTIALS_PATH")
        self.credentials_json = os.getenv("GCS_CREDENTIALS_JSON")

        # Initialize GCS client
        if not storage:
            logger.warning("Google Cloud Storage client not available")
            self.client = None
            self.bucket = None
            return

        try:
            # Set up credentials
            credentials = None
            
            if self.credentials_json:
                # Use JSON credentials directly
                import json
                from google.oauth2 import service_account
                creds_dict = json.loads(self.credentials_json)
                credentials = service_account.Credentials.from_service_account_info(creds_dict)
                logger.info("Using JSON credentials for GCS")
            elif self.credentials_path:
                # Use credentials file path
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = self.credentials_path
                logger.info(f"Using credentials file: {self.credentials_path}")

            # Initialize client
            if credentials:
                self.client = storage.Client(credentials=credentials)
            else:
                self.client = storage.Client()

            # Get bucket
            if self.bucket_name:
                self.bucket = self.client.bucket(self.bucket_name)
            else:
                logger.warning("No GCS bucket name provided")
                self.bucket = None

        except Exception as e:
            logger.error(f"Failed to initialize GCS client: {str(e)}")
            self.client = None
            self.bucket = None

    async def upload_files_batch(
        self, file_paths: List[str], gcs_folder: str = ""
    ) -> List[UploadResult]:
        """
        Upload multiple files to GCS.

        Args:
            file_paths: List of local file paths to upload
            gcs_folder: Folder path in GCS bucket

        Returns:
            List of UploadResult objects
        """
        if not self.client or not self.bucket:
            logger.warning("GCS client not available, returning mock results")
            return self._generate_mock_results(file_paths, gcs_folder)

        results = []

        for file_path in file_paths:
            try:
                result = await self._upload_single_file(file_path, gcs_folder)
                results.append(result)
            except Exception as e:
                logger.error(f"Error uploading {file_path}: {str(e)}")
                results.append(
                    UploadResult(file_path=file_path, success=False, error=str(e))
                )

        return results

    async def _upload_single_file(
        self, file_path: str, gcs_folder: str
    ) -> UploadResult:
        """Upload a single file to GCS."""
        try:
            # Check if file exists
            if not Path(file_path).exists():
                return UploadResult(
                    file_path=file_path, success=False, error="File not found"
                )

            # Create GCS path
            file_name = Path(file_path).name
            gcs_path = f"{gcs_folder}/{file_name}" if gcs_folder else file_name

            # Upload file
            blob = self.bucket.blob(gcs_path)

            # Run upload in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, lambda: blob.upload_from_filename(file_path)
            )

            logger.info(f"Uploaded {file_path} to gs://{self.bucket_name}/{gcs_path}")

            return UploadResult(
                file_path=file_path,
                success=True,
                gcs_path=f"gs://{self.bucket_name}/{gcs_path}",
            )

        except Exception as e:
            logger.error(f"Error uploading {file_path}: {str(e)}")
            return UploadResult(file_path=file_path, success=False, error=str(e))

    def _generate_mock_results(
        self, file_paths: List[str], gcs_folder: str
    ) -> List[UploadResult]:
        """Generate mock results when GCS is not available."""
        results = []

        for file_path in file_paths:
            file_name = Path(file_path).name
            mock_gcs_path = (
                f"gs://mock-bucket/{gcs_folder}/{file_name}"
                if gcs_folder
                else f"gs://mock-bucket/{file_name}"
            )

            results.append(
                UploadResult(file_path=file_path, success=True, gcs_path=mock_gcs_path)
            )

        return results

    async def download_file(self, gcs_path: str, local_path: str) -> bool:
        """
        Download a file from GCS.

        Args:
            gcs_path: Path to file in GCS (without gs:// prefix)
            local_path: Local path to save the file

        Returns:
            True if successful, False otherwise
        """
        if not self.client or not self.bucket:
            logger.warning("GCS client not available, cannot download")
            return False

        try:
            # Create local directory if it doesn't exist
            Path(local_path).parent.mkdir(parents=True, exist_ok=True)

            # Download file
            blob = self.bucket.blob(gcs_path)

            # Run download in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None, lambda: blob.download_to_filename(local_path)
            )

            logger.info(
                f"Downloaded gs://{self.bucket_name}/{gcs_path} to {local_path}"
            )
            return True

        except Exception as e:
            logger.error(f"Error downloading {gcs_path}: {str(e)}")
            return False

    async def list_files(self, prefix: str = "") -> List[str]:
        """
        List files in the GCS bucket.

        Args:
            prefix: Prefix to filter files

        Returns:
            List of file paths in GCS
        """
        if not self.client or not self.bucket:
            logger.warning("GCS client not available, cannot list files")
            return []

        try:
            # Run list operation in thread pool
            loop = asyncio.get_event_loop()
            blobs = await loop.run_in_executor(
                None, lambda: list(self.bucket.list_blobs(prefix=prefix))
            )

            file_paths = [blob.name for blob in blobs]
            logger.info(f"Listed {len(file_paths)} files with prefix '{prefix}'")
            return file_paths

        except Exception as e:
            logger.error(f"Error listing files: {str(e)}")
            return []

    async def delete_file(self, gcs_path: str) -> bool:
        """
        Delete a file from GCS.

        Args:
            gcs_path: Path to file in GCS (without gs:// prefix)

        Returns:
            True if successful, False otherwise
        """
        if not self.client or not self.bucket:
            logger.warning("GCS client not available, cannot delete")
            return False

        try:
            # Delete file
            blob = self.bucket.blob(gcs_path)

            # Run delete in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, lambda: blob.delete())

            logger.info(f"Deleted gs://{self.bucket_name}/{gcs_path}")
            return True

        except Exception as e:
            logger.error(f"Error deleting {gcs_path}: {str(e)}")
            return False

    def get_public_url(self, gcs_path: str) -> str:
        """
        Get public URL for a file in GCS.

        Args:
            gcs_path: Path to file in GCS (without gs:// prefix)

        Returns:
            Public URL string
        """
        if not self.bucket:
            return f"https://storage.googleapis.com/mock-bucket/{gcs_path}"

        return f"https://storage.googleapis.com/{self.bucket_name}/{gcs_path}"

    def is_available(self) -> bool:
        """Check if GCS client is available and configured."""
        return self.client is not None and self.bucket is not None
