"""Singleton responsible for S3 connection configuration and lifecycle."""

from __future__ import annotations

import os
from threading import Lock
from typing import Any, ClassVar, Self, cast

import boto3
from botocore.exceptions import ClientError


class S3Engine:
    """Lazily creates and shares one S3 client across repositories.

    The first instance configures the singleton from explicit arguments or
    environment variables. Later instantiations return the same configured
    instance, so all repositories use the same client and bucket.

    Attributes:
        endpoint_url (str | None): S3-compatible server URL.
        access_key (str | None): S3 access identifier.
        secret_key (str | None): S3 secret key.
        bucket_name (str | None): Bucket used by S3 operations.
        _client (Any | None): Lazily initialized or injected S3 client.
    """

    _instance: ClassVar[S3Engine | None] = None
    _instance_lock: ClassVar[Lock] = Lock()

    def __new__(
        cls,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        bucket_name: str | None = None,
        s3_client: Any | None = None,
    ) -> Self:
        """Returns the shared engine, configuring it on first creation.

        Args:
            endpoint_url: S3-compatible server URL.
            access_key: S3 access identifier.
            secret_key: S3 secret key.
            bucket_name: Bucket used by repository operations.
            s3_client: Existing client, mainly for tests.

        Returns:
            S3Engine: The process-wide S3 engine instance.
        """
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._configure(
                        endpoint_url,
                        access_key,
                        secret_key,
                        bucket_name,
                        s3_client,
                    )
                    cls._instance = instance
        return cast(Self, cls._instance)

    def _configure(
        self,
        endpoint_url: str | None,
        access_key: str | None,
        secret_key: str | None,
        bucket_name: str | None,
        s3_client: Any | None,
    ) -> None:
        """Stores connection settings without opening a network connection."""
        self.endpoint_url = endpoint_url or os.getenv("SEAWEEDFS3_ENDPOINT_URL")
        self.endpoint_url = self.endpoint_url or os.getenv("SEAWEEDFS3_LINK")
        self.access_key = access_key or os.getenv("SEAWEEDFS3_ACCESS_KEY")
        self.secret_key = secret_key or os.getenv("SEAWEEDFS3_SECRET_KEY")
        self.bucket_name = bucket_name or os.getenv("SEAWEEDFS3_BUCKET")
        self.bucket_name = self.bucket_name or os.getenv("SEAWEEDFS3_BUCKET_NAME")
        self._client = s3_client

    def set_client(self, s3_client: Any) -> None:
        """Replaces the client, primarily for dependency injection in tests.

        Args:
            s3_client: S3-compatible client to share.
        """
        self._client = s3_client

    def get_client(self) -> Any:
        """Returns the shared client, creating it on the first call.

        Returns:
            Any: The shared boto3 S3 client.

        Raises:
            ValueError: If endpoint or credentials are missing.
        """
        if self._client is not None:
            return self._client
        if not self.endpoint_url:
            raise ValueError("SEAWEEDFS3_ENDPOINT_URL is required")
        if not self.access_key:
            raise ValueError("SEAWEEDFS3_ACCESS_KEY is required")
        if not self.secret_key:
            raise ValueError("SEAWEEDFS3_SECRET_KEY is required")

        session = boto3.Session(
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
        )
        self._client = cast(
            Any,
            session.client(  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType, reportUnknownArgumentType]
                # boto3's dynamic factory is not fully typed;
                "s3",
                endpoint_url=self.endpoint_url,
            ),
        )
        return self._client

    def get_bucket(self) -> str:
        """Returns the bucket used by repository operations.

        Returns:
            str: Configured S3 bucket name.

        Raises:
            ValueError: If the bucket name is missing.
        """
        if not self.bucket_name:
            raise ValueError("SEAWEEDFS3_BUCKET is required")
        return self.bucket_name

    def ensure_bucket(self) -> None:
        """Creates the bucket if it does not exist yet.

        Raises:
            ValueError: If the bucket name or connection settings are missing.
            ClientError: If S3 refuses the check for another reason than
                a missing bucket.
        """
        s3 = self.get_client()
        bucket = self.get_bucket()
        try:
            s3.head_bucket(Bucket=bucket)
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code", ""))
            if code not in {"404", "NoSuchBucket"}:
                raise
            s3.create_bucket(Bucket=bucket)

    def __enter__(self) -> Self:
        """Initializes the connection and returns the shared engine.

        Returns:
            S3Engine: This configured engine.
        """
        self.get_client()
        return self

    def __exit__(self, *_args: object) -> None:
        """Closes the shared S3 client at the end of a context block."""
        self.close()

    def close(self) -> None:
        """Closes the client and allows a later call to reconnect."""
        if self._client is not None:
            close = getattr(self._client, "close", None)
            if close is not None:
                close()
            self._client = None
