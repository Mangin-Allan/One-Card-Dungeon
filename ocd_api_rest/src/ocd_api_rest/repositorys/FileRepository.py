from __future__ import annotations

import os
from math import ceil
from pathlib import PurePosixPath
from typing import Any, cast

import boto3
from botocore.exceptions import ClientError

from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.shared.FilterOption import (
    FilterCondition,
    FilterGroup,
    FilterOption,
)
from ocd_api_rest.shared.ResponcePage import ResponcePage


class FileRepository(IRepo[FileEntity, FileEntity]):
    """SeaweedFS S3-compatible repository for text files.

    Configuration is read from constructor arguments or environment variables:
    ``SEAWEEDFS3_ENDPOINT_URL``, ``SEAWEEDFS3_BUCKET``,
    ``SEAWEEDFS3_ACCESS_KEY`` and ``SEAWEEDFS3_SECRET_KEY``.
    """

    _FIELD_NAMES = {"path", "data"}

    def __init__(
        self,
        endpoint_url: str | None = None,
        bucket_name: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        base_dir: str = "",
        s3_client: Any | None = None,
        **kwargs: Any,
    ) -> None:
        if s3_client is None:
            s3_client = kwargs.pop("s3", None)
        if s3_client is None:
            s3_client = kwargs.pop("client", None)

        endpoint_url = endpoint_url or kwargs.pop("link", None)
        endpoint_url = endpoint_url or os.getenv("SEAWEEDFS3_ENDPOINT_URL")
        endpoint_url = endpoint_url or os.getenv("SEAWEEDFS3_LINK")

        bucket_name = bucket_name or kwargs.pop("bucket", None)
        bucket_name = bucket_name or os.getenv("SEAWEEDFS3_BUCKET")
        bucket_name = bucket_name or os.getenv("SEAWEEDFS3_BUCKET_NAME")

        access_key = access_key or kwargs.pop("acces_key", None)
        access_key = access_key or kwargs.pop("access_key", None)
        access_key = access_key or os.getenv("SEAWEEDFS3_ACCESS_KEY")

        secret_key = secret_key or kwargs.pop("secretkey", None)
        secret_key = secret_key or kwargs.pop("secret_key", None)
        secret_key = secret_key or os.getenv("SEAWEEDFS3_SECRET_KEY")

        if kwargs:
            unexpected = ", ".join(sorted(kwargs))
            raise TypeError(f"Unexpected FileRepository arguments: {unexpected}")

        self.endpoint_url = endpoint_url
        self.bucket_name = bucket_name
        self.access_key = access_key
        self.secret_key = secret_key
        self.base_dir = base_dir.strip("/")
        self.s3 = s3_client

    def _ensure_connection(self) -> Any:
        if self.s3 is not None:
            return self.s3
        if not self.endpoint_url:
            raise ValueError("SEAWEEDFS3_ENDPOINT_URL is required")
        if not self.bucket_name:
            raise ValueError("SEAWEEDFS3_BUCKET is required")
        if not self.access_key:
            raise ValueError("SEAWEEDFS3_ACCESS_KEY is required")
        if not self.secret_key:
            raise ValueError("SEAWEEDFS3_SECRET_KEY is required")

        session = boto3.Session(
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
        )
        self.s3 = cast(
            Any,
            session.client(  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType, reportUnknownArgumentType]
                "s3",
                endpoint_url=self.endpoint_url,
            ),
        )
        return self.s3

    def close(self) -> None:
        if self.s3 is not None:
            close = getattr(self.s3, "close", None)
            if close is not None:
                close()

    def __enter__(self) -> "FileRepository":
        self._ensure_connection()
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def _key(self, path: int | str) -> str:
        key = str(path).strip("/")
        if self.base_dir and not key.startswith(f"{self.base_dir}/"):
            return f"{self.base_dir}/{key}"
        return key

    async def get(self, id: int | str) -> FileEntity | None:
        s3 = self._ensure_connection()
        key = self._key(id)

        try:
            response = s3.get_object(Bucket=self.bucket_name, Key=key)
            body = response["Body"].read()
        except KeyError:
            return None
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NoSuchObject"}:
                return None
            raise

        return FileEntity(path=key, data=body.decode("utf-8"))

    async def getAll(self, filters: FilterOption) -> ResponcePage[FileEntity]:
        s3 = self._ensure_connection()
        prefix = f"{self.base_dir}/" if self.base_dir else ""

        objects: list[dict[str, Any]] = []
        continuation_token: str | None = None
        while True:
            request: dict[str, Any] = {
                "Bucket": self.bucket_name,
                "Prefix": prefix,
            }
            if continuation_token is not None:
                request["ContinuationToken"] = continuation_token

            response = s3.list_objects_v2(**request)
            objects.extend(response.get("Contents", []))
            if not response.get("IsTruncated"):
                break
            continuation_token = response.get("NextContinuationToken")

        files: list[FileEntity] = []
        for item in objects:
            key = str(item["Key"])
            file = await self.get(key)
            if file is not None:
                files.append(file)

        filtered = [
            file
            for file in files
            if self._matches_expression(file, filters.filters)
        ]

        for key, direction in reversed(list(filters.order.items())):
            if key not in self._FIELD_NAMES:
                raise ValueError(
                    f"Unknown FileEntity filter or order field: {key}"
                )
            reverse = direction == "DEC"
            filtered.sort(
                key=lambda file, field=key: getattr(file, field),
                reverse=reverse,
            )

        total_page = ceil(len(filtered) / filters.count)
        start = (filters.page - 1) * filters.count
        end = start + filters.count
        return ResponcePage[FileEntity](
            data=filtered[start:end],
            page=filters.page,
            total_page=total_page,
        )

    async def create(self, data: FileEntity) -> FileEntity:
        s3 = self._ensure_connection()
        real_path = await self.find_available_path(data.path)
        key = self._key(real_path)
        s3.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=data.data.encode("utf-8"),
        )
        return FileEntity(path=key, data=data.data)

    async def find_available_path(self, save_name: str) -> str:
        """Return the first available numbered path for a save name."""
        name = save_name.strip("/")
        path = PurePosixPath(name)
        suffix = path.suffix
        stem = str(path.with_suffix("")) if suffix else name

        number = 1
        while True:
            candidate = f"{stem}{number}{suffix}"
            if await self.get(candidate) is None:
                return candidate
            number += 1

    async def update(self, id: int | str, data: FileEntity) -> FileEntity:
        existing = await self.get(id)
        if existing is None:
            raise ValueError(f"File with path {id} not found")
        s3 = self._ensure_connection()
        key = self._key(id)
        s3.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=data.data.encode("utf-8"),
        )
        return FileEntity(path=key, data=data.data)

    async def delete(self, id: int | str) -> bool:
        s3 = self._ensure_connection()
        key = self._key(id)
        existing = await self.get(key)
        if existing is None:
            return False
        s3.delete_object(Bucket=self.bucket_name, Key=key)
        return True

    async def find(self, path: str) -> FileEntity | None:
        """Search for and retrieve one file by path."""
        return await self.get(path)

    def _matches_expression(
        self,
        file: FileEntity,
        expression: FilterCondition | FilterGroup | None,
    ) -> bool:
        if expression is None:
            return True
        if isinstance(expression, FilterCondition):
            if expression.field not in self._FIELD_NAMES:
                raise ValueError(
                    f"Unknown FileEntity filter or order field: "
                    f"{expression.field}"
                )
            return getattr(file, expression.field) == expression.value

        matches = [
            self._matches_expression(file, item)
            for item in expression.conditions
        ]
        return all(matches) if expression.operator == "AND" else any(matches)
