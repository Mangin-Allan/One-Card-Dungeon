"""S3-compatible repository for textual save contents."""

from __future__ import annotations

from math import ceil
from pathlib import PurePosixPath
from typing import Any, ClassVar

from botocore.exceptions import ClientError
from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.shared.FilterOption import (
    FilterCondition,
    FilterGroup,
    FilterOption,
)
from ocd_api_rest.shared.ResponcePage import ResponcePage
from ocd_api_rest.shared.S3Engine import S3Engine


class FileRepository(IRepo[FileEntity, FileEntity]):
    """Repository for textual files stored in an S3-compatible bucket.

    Attributes:
        engine (S3Engine): Shared engine managing S3 configuration and lifecycle.
        base_dir (str): Optional business prefix applied to bucket keys.
        _FIELD_NAMES (set[str]): Fields available for file filtering and ordering.

    The repository owns file operations and filtering only. Connection settings,
    bucket selection, client creation, and client cleanup are delegated to
    ``S3Engine``.
    """

    _FIELD_NAMES: ClassVar = {"path", "data"}

    def __init__(
        self,
        engine: S3Engine | None = None,
        base_dir: str = "",
    ) -> None:
        """Configures file-key handling without opening an S3 connection.

        Args:
            engine (S3Engine | None): Shared S3 connection manager. When omitted,
                the process-wide singleton is used.
            base_dir (str): Business prefix stripped of edge slashes and applied
                to keys.

        Returns:
            None: The repository instance is initialized without a return value.
        """
        self.base_dir = base_dir.strip("/")
        self.engine = engine or S3Engine()

    def _key(self, path: int | str) -> str:
        """Builds the S3 key with the optional base directory.

        Args:
            path (int | str): Relative path or identifier to convert into a key.

        Returns:
            str: S3 key with the ``base_dir`` prefix when required.
        """
        key = str(path).strip("/")
        if self.base_dir and not key.startswith(f"{self.base_dir}/"):
            return f"{self.base_dir}/{key}"
        return key

    async def get(self, id: int | str) -> FileEntity | None:
        """Downloads an S3 object and decodes it as UTF-8 text.

        Args:
            id (int | str): Identifier or complete path of the object.

        Returns:
            FileEntity | None: Entity containing the key and content, or
                ``None`` if absent.
        """
        s3 = self.engine.get_client()
        bucket = self.engine.get_bucket()
        key = self._key(id)

        try:
            response = s3.get_object(Bucket=bucket, Key=key)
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
        """Lists, filters, orders, and paginates S3 bucket objects.

        Args:
            filters (FilterOption): Conditions, ordering fields, page, and page size.

        Returns:
            ResponcePage[FileEntity]: Page of file entities matching the options.

        Raises:
            ValueError: If a filter or ordering field is not allowed.
        """
        s3 = self.engine.get_client()
        bucket = self.engine.get_bucket()
        prefix = f"{self.base_dir}/" if self.base_dir else ""

        objects: list[dict[str, Any]] = []
        continuation_token: str | None = None
        while True:
            request: dict[str, Any] = {
                "Bucket": bucket,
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
        """Writes a new object under an available path.

        Args:
            data (FileEntity): Desired path and textual content to store.

        Returns:
            FileEntity: Entity containing the key actually used and its content.
        """
        s3 = self.engine.get_client()
        bucket = self.engine.get_bucket()
        real_path = await self.find_available_path(data.path)
        key = self._key(real_path)
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=data.data.encode("utf-8"),
        )
        return FileEntity(path=key, data=data.data)

    async def find_available_path(self, save_name: str) -> str:
        """Returns the first available numbered path.

        Args:
            save_name (str): Proposed path without surrounding slash characters.

        Returns:
            str: Available path, with a numeric suffix added when necessary.
        """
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
        """Replaces the content of an existing S3 object.

        Args:
            id (int | str): Identifier or path of the object to replace.
            data (FileEntity): New entity; its content is used for the write.

        Returns:
            FileEntity: Entity representing the replaced object.

        Raises:
            ValueError: If no object exists at this key.
        """
        existing = await self.get(id)
        if existing is None:
            raise ValueError(f"File with path {id} not found")
        s3 = self.engine.get_client()
        bucket = self.engine.get_bucket()
        key = self._key(id)
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=data.data.encode("utf-8"),
        )
        return FileEntity(path=key, data=data.data)

    async def delete(self, id: int | str) -> bool:
        """Deletes an S3 object if its key still exists.

        Args:
            id (int | str): Identifier or path of the object to delete.

        Returns:
            bool: ``True`` if the object was deleted, otherwise ``False``.
        """
        s3 = self.engine.get_client()
        bucket = self.engine.get_bucket()
        key = self._key(id)
        existing = await self.get(key)
        if existing is None:
            return False
        s3.delete_object(Bucket=bucket, Key=key)
        return True

    async def find(self, path: str) -> FileEntity | None:
        """Searches for and retrieves a file by path.

        Args:
            path (str): S3 path to retrieve.

        Returns:
            FileEntity | None: Found entity, or ``None`` if no key matches.
        """
        return await self.get(path)

    def _matches_expression(
        self,
        file: FileEntity,
        expression: FilterCondition | FilterGroup | None,
    ) -> bool:
        """Recursively evaluates a filter expression against a file.

        Args:
            file (FileEntity): Entity to compare with the expression.
            expression (FilterCondition | FilterGroup | None): Condition, logical
                group, or no filter.

        Returns:
            bool: ``True`` if the file satisfies the expression.

        Raises:
            ValueError: If a field used by a condition is not allowed.
        """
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
