import asyncio
from collections.abc import Coroutine
from io import BytesIO
from typing import Any, TypeVar
from unittest.mock import MagicMock

from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.repositorys.FileRepository import FileRepository
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterOption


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

    s3.get_object.side_effect = get_object
    s3.put_object.side_effect = put_object
    s3.list_objects_v2.side_effect = list_objects_v2
    s3.delete_object.side_effect = delete_object
    return s3


def test_get_reads_file_from_s3() -> None:
    s3 = make_s3({"save.txt": b"hello"})
    repository = FileRepository(bucket_name="saves", s3_client=s3)

    assert run(repository.get("save.txt")) == FileEntity(
        path="save.txt",
        data="hello",
    )


def test_create_uploads_file_to_s3() -> None:
    files: dict[str, bytes] = {}
    s3 = make_s3(files)
    repository = FileRepository(bucket_name="saves", s3_client=s3)
    file = FileEntity(path="save.txt", data="content")

    created = run(repository.create(file))

    assert created.path == "save1.txt"
    assert files["save1.txt"] == b"content"


def test_create_increments_save_name_until_path_is_available() -> None:
    s3 = make_s3(
        {
            "save1.txt": b"first",
            "save2.txt": b"second",
        }
    )
    repository = FileRepository(bucket_name="saves", s3_client=s3)

    created = run(
        repository.create(FileEntity(path="save.txt", data="third"))
    )

    assert created.path == "save3.txt"
    assert s3.get_object.call_count >= 3
    assert s3.put_object.call_args.kwargs["Key"] == "save3.txt"


def test_get_all_filters_and_paginates_files() -> None:
    s3 = make_s3(
        {
            "alpha.txt": b"same",
            "beta.txt": b"different",
        }
    )
    repository = FileRepository(bucket_name="saves", s3_client=s3)
    filters = FilterOption(
        filters=FilterCondition(field="data", value="same"),
        page=1,
        count=10,
    )

    page = run(repository.getAll(filters))

    assert page.page == 1
    assert page.total_page == 1
    assert page.data == [FileEntity(path="alpha.txt", data="same")]
