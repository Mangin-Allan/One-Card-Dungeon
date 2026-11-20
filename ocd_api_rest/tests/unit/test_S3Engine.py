from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError
from ocd_api_rest.shared.S3Engine import S3Engine


@pytest.fixture(autouse=True)
def reset_engine() -> None:
    S3Engine._instance = None # pyright: ignore[reportPrivateUsage] <- correct car on est dans les tests


def test_s3_engine_is_a_singleton() -> None:
    first = S3Engine(s3_client=MagicMock())
    second = S3Engine()

    assert first is second


def test_s3_engine_reuses_the_same_client() -> None:
    client = MagicMock()
    engine = S3Engine(s3_client=client)

    assert engine.get_client() is client


def test_s3_engine_creates_client_lazily() -> None:
    engine = S3Engine()
    engine._client = None # pyright: ignore[reportPrivateUsage] <- correct car on est dans les tests
    engine.endpoint_url = "http://localhost:8333"
    engine.access_key = "access"
    engine.secret_key = "secret"

    with patch("ocd_api_rest.shared.S3Engine.boto3.Session") as session:
        client = MagicMock()
        session.return_value.client.return_value = client

        assert engine.get_client() is client
        assert engine.get_client() is client
        session.return_value.client.assert_called_once()


def _client_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code}}, "HeadBucket")


def test_ensure_bucket_keeps_existing_bucket() -> None:
    client = MagicMock()
    engine = S3Engine(bucket_name="saves", s3_client=client)

    engine.ensure_bucket()

    client.head_bucket.assert_called_once_with(Bucket="saves")
    client.create_bucket.assert_not_called()


@pytest.mark.parametrize("code", ["404", "NoSuchBucket"])
def test_ensure_bucket_creates_missing_bucket(code: str) -> None:
    client = MagicMock()
    client.head_bucket.side_effect = _client_error(code)
    engine = S3Engine(bucket_name="saves", s3_client=client)

    engine.ensure_bucket()

    client.create_bucket.assert_called_once_with(Bucket="saves")


def test_ensure_bucket_raises_other_errors() -> None:
    client = MagicMock()
    client.head_bucket.side_effect = _client_error("403")
    engine = S3Engine(bucket_name="saves", s3_client=client)

    with pytest.raises(ClientError):
        engine.ensure_bucket()

    client.create_bucket.assert_not_called()
