import asyncio
from collections.abc import Coroutine
from io import BytesIO
from typing import Any, TypeVar
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError
from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.repositorys.FileRepository import FileRepository
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterOption
from ocd_api_rest.shared.S3Engine import S3Engine

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


def make_s3(files: dict[str, bytes]) -> MagicMock:
    s3 = MagicMock()

    def get_object(Bucket: str, Key: str) -> dict[str, Any]:
        if Key not in files:
            raise KeyError(Key)
        return {"Body": BytesIO(files[Key])}

    def put_object(Bucket: str, Key: str, Body: bytes) -> None:
        files[Key] = Body

    def list_objects_v2(Bucket: str, Prefix: str = "") -> dict[str, Any]:
        return {
            "Contents": [
                {"Key": key}
                for key in files
                if key.startswith(Prefix)
            ],
            "IsTruncated": False,
        }

    def delete_object(Bucket: str, Key: str) -> None:
        files.pop(Key, None)

    def head_object(Bucket: str, Key: str) -> dict[str, Any]:
        if Key not in files:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        return {"ContentLength": len(files[Key])}

    s3.get_object.side_effect = get_object
    s3.head_object.side_effect = head_object
    s3.put_object.side_effect = put_object
    s3.list_objects_v2.side_effect = list_objects_v2
    s3.delete_object.side_effect = delete_object
    return s3


def make_repository(files: dict[str, bytes]) -> tuple[FileRepository, MagicMock]:
    s3 = make_s3(files)
    S3Engine._instance = None # pyright: ignore[reportPrivateUsage] <- correct car on est dans les tests
    engine = S3Engine(bucket_name="saves", s3_client=s3)
    return FileRepository(engine=engine), s3


def test_get_reads_file_from_s3() -> None:
    repository, _s3 = make_repository({"save.txt": b"hello"})

    assert run(repository.get("save.txt")) == FileEntity(
        path="save.txt",
        data="hello",
    )


def test_create_uploads_file_to_s3() -> None:
    files: dict[str, bytes] = {}
    repository, _s3 = make_repository(files)
    file = FileEntity(path="saves/7.json", data="content")

    created = run(repository.create(file))

    assert created.path == "saves/7.json"
    assert files["saves/7.json"] == b"content"


def test_get_all_filters_and_paginates_files() -> None:
    repository, _s3 = make_repository(
        {
            "alpha.txt": b"same",
            "beta.txt": b"different",
        }
    )
    filters = FilterOption(
        filters=FilterCondition(field="data", value="same"),
        page=1,
        count=10,
    )

    page = run(repository.getAll(filters))

    assert page.page == 1
    assert page.total_page == 1
    assert page.data == [FileEntity(path="alpha.txt", data="same")]


def test_update_replaces_the_content_without_downloading_it() -> None:
    files = {"saves/7.json": b"old"}
    repository, s3 = make_repository(files)

    updated = run(repository.update("saves/7.json", FileEntity(path="saves/7.json", data="new")))

    assert updated == FileEntity(path="saves/7.json", data="new")
    assert files["saves/7.json"] == b"new"
    s3.get_object.assert_not_called()


def test_update_rejects_a_missing_file() -> None:
    repository, s3 = make_repository({})

    with pytest.raises(ValueError):
        run(repository.update("saves/7.json", FileEntity(path="saves/7.json", data="new")))

    s3.put_object.assert_not_called()


def test_delete_removes_the_file_without_downloading_it() -> None:
    files = {"saves/7.json": b"data"}
    repository, s3 = make_repository(files)

    assert run(repository.delete("saves/7.json")) is True

    assert files == {}
    s3.get_object.assert_not_called()


def test_delete_of_a_missing_file_returns_false() -> None:
    repository, s3 = make_repository({})

    assert run(repository.delete("saves/7.json")) is False

    s3.delete_object.assert_not_called()


def test_exists_lets_other_s3_errors_through() -> None:
    repository, s3 = make_repository({})
    s3.head_object.side_effect = ClientError({"Error": {"Code": "403"}}, "HeadObject")

    with pytest.raises(ClientError):
        run(repository.delete("saves/7.json"))
