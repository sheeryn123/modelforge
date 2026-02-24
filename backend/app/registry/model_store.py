"""S3/MinIO artifact storage for model files.

Handles upload, download, listing, deletion, and checksum verification
for model artifacts stored in S3-compatible object storage.
"""
import hashlib
import io
import os
import tempfile
from typing import BinaryIO, Dict, List, Optional, Tuple

import boto3
import structlog
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from app.config import settings
from app.core.exceptions import NotFoundError, StorageError

logger = structlog.get_logger(__name__)


class ModelStore:
    """Interface for storing and retrieving model artifacts from S3/MinIO."""

    def __init__(
        self,
        endpoint_url: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        bucket: Optional[str] = None,
        region: Optional[str] = None,
    ):
        self._endpoint = endpoint_url or settings.S3_ENDPOINT
        self._access_key = access_key or settings.S3_ACCESS_KEY
        self._secret_key = secret_key or settings.S3_SECRET_KEY
        self._bucket = bucket or settings.S3_BUCKET_MODELS
        self._region = region or settings.S3_REGION

        self._client = boto3.client(
            "s3",
            endpoint_url=self._endpoint,
            aws_access_key_id=self._access_key,
            aws_secret_access_key=self._secret_key,
            region_name=self._region,
            config=BotoConfig(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )

    def _model_prefix(self, model_name: str, version: str) -> str:
        """Build the S3 key prefix for a model version."""
        return f"models/{model_name}/{version}"

    def _artifact_key(self, model_name: str, version: str, filename: str) -> str:
        """Build the full S3 key for an artifact file."""
        return f"{self._model_prefix(model_name, version)}/{filename}"

    def compute_checksum(self, data: bytes) -> str:
        """Compute SHA-256 checksum for binary data."""
        return hashlib.sha256(data).hexdigest()

    def compute_file_checksum(self, file_path: str, chunk_size: int = 8192) -> str:
        """Compute SHA-256 checksum for a file on disk."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                sha256.update(chunk)
        return sha256.hexdigest()

    def upload_artifact(
        self,
        model_name: str,
        version: str,
        filename: str,
        data: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
    ) -> Tuple[str, str, int]:
        """Upload a model artifact to S3.

        Args:
            model_name: Registered model name.
            version: Model version string.
            filename: Name for the artifact file.
            data: Raw bytes of the artifact.
            content_type: MIME type.
            metadata: Optional S3 object metadata.

        Returns:
            Tuple of (artifact_uri, checksum_sha256, size_bytes).

        Raises:
            StorageError: If the upload fails.
        """
        key = self._artifact_key(model_name, version, filename)
        checksum = self.compute_checksum(data)
        size_bytes = len(data)

        extra_args = {"ContentType": content_type}
        if metadata:
            extra_args["Metadata"] = metadata

        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                **extra_args,
            )
            logger.info(
                "Artifact uploaded",
                bucket=self._bucket,
                key=key,
                size_bytes=size_bytes,
                checksum=checksum[:12],
            )
        except ClientError as e:
            raise StorageError(
                f"Failed to upload artifact '{filename}': {e}",
                details={"key": key, "bucket": self._bucket},
            )

        artifact_uri = f"s3://{self._bucket}/{key}"
        return artifact_uri, checksum, size_bytes

    def upload_file(
        self,
        model_name: str,
        version: str,
        file_path: str,
        filename: Optional[str] = None,
    ) -> Tuple[str, str, int]:
        """Upload a file from disk to S3.

        Args:
            model_name: Registered model name.
            version: Model version string.
            file_path: Path to the local file.
            filename: Override for the S3 filename (defaults to basename).

        Returns:
            Tuple of (artifact_uri, checksum_sha256, size_bytes).
        """
        if not os.path.exists(file_path):
            raise StorageError(f"File not found: {file_path}")

        if filename is None:
            filename = os.path.basename(file_path)

        with open(file_path, "rb") as f:
            data = f.read()

        return self.upload_artifact(model_name, version, filename, data)

    def upload_stream(
        self,
        model_name: str,
        version: str,
        filename: str,
        stream: BinaryIO,
        content_type: str = "application/octet-stream",
    ) -> Tuple[str, str, int]:
        """Upload from a file-like stream (e.g., FastAPI UploadFile)."""
        data = stream.read()
        return self.upload_artifact(model_name, version, filename, data, content_type)

    def download_artifact(self, model_name: str, version: str, filename: str) -> bytes:
        """Download an artifact's bytes.

        Raises:
            NotFoundError: If the artifact does not exist.
        """
        key = self._artifact_key(model_name, version, filename)
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code in ("NoSuchKey", "404"):
                raise NotFoundError(f"Artifact not found: {key}")
            raise StorageError(f"Failed to download artifact: {e}")

    def download_to_file(
        self, model_name: str, version: str, filename: str, dest_path: Optional[str] = None
    ) -> str:
        """Download an artifact to a local file.

        Args:
            dest_path: Destination path. If None, uses a temp directory.

        Returns:
            Path to the downloaded file.
        """
        data = self.download_artifact(model_name, version, filename)
        if dest_path is None:
            dest_dir = tempfile.mkdtemp(prefix="modelforge_")
            dest_path = os.path.join(dest_dir, filename)

        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        with open(dest_path, "wb") as f:
            f.write(data)
        return dest_path

    def delete_artifact(self, model_name: str, version: str, filename: str) -> bool:
        """Delete a single artifact. Returns True if deleted."""
        key = self._artifact_key(model_name, version, filename)
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
            logger.info("Artifact deleted", key=key)
            return True
        except ClientError as e:
            logger.warning("Failed to delete artifact", key=key, error=str(e))
            return False

    def delete_version_artifacts(self, model_name: str, version: str) -> int:
        """Delete all artifacts for a model version. Returns count of deleted objects."""
        prefix = self._model_prefix(model_name, version) + "/"
        deleted = 0
        try:
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                objects = page.get("Contents", [])
                if not objects:
                    continue
                delete_keys = [{"Key": obj["Key"]} for obj in objects]
                self._client.delete_objects(
                    Bucket=self._bucket,
                    Delete={"Objects": delete_keys},
                )
                deleted += len(delete_keys)
        except ClientError as e:
            raise StorageError(f"Failed to delete version artifacts: {e}")

        logger.info("Version artifacts deleted", model=model_name, version=version, count=deleted)
        return deleted

    def list_artifacts(self, model_name: str, version: str) -> List[Dict[str, any]]:
        """List all artifacts for a model version."""
        prefix = self._model_prefix(model_name, version) + "/"
        artifacts = []
        try:
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                for obj in page.get("Contents", []):
                    artifacts.append({
                        "key": obj["Key"],
                        "filename": obj["Key"].split("/")[-1],
                        "size_bytes": obj["Size"],
                        "last_modified": obj["LastModified"].isoformat(),
                    })
        except ClientError as e:
            raise StorageError(f"Failed to list artifacts: {e}")

        return artifacts

    def artifact_exists(self, model_name: str, version: str, filename: str) -> bool:
        """Check if an artifact exists in storage."""
        key = self._artifact_key(model_name, version, filename)
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except ClientError:
            return False

    def get_presigned_url(
        self, model_name: str, version: str, filename: str, expires_in: int = 3600
    ) -> str:
        """Generate a presigned download URL.

        Args:
            expires_in: URL expiration in seconds (default 1 hour).
        """
        key = self._artifact_key(model_name, version, filename)
        try:
            url = self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_in,
            )
            return url
        except ClientError as e:
            raise StorageError(f"Failed to generate presigned URL: {e}")

    def verify_checksum(
        self, model_name: str, version: str, filename: str, expected_checksum: str
    ) -> bool:
        """Download an artifact and verify its SHA-256 checksum."""
        data = self.download_artifact(model_name, version, filename)
        actual = self.compute_checksum(data)
        return actual == expected_checksum


# Module-level singleton
_store: Optional[ModelStore] = None


def get_model_store() -> ModelStore:
    """Get or create the global ModelStore instance."""
    global _store
    if _store is None:
        _store = ModelStore()
    return _store
