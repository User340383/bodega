"""ObjectStorage (M3 4.1, 5.4): the S3-compatible client used for MinIO locally and Cloudflare R2
in production, tested without a network through botocore's Stubber (it fails on any unexpected
call). Covers bucket creation, permission failures, outages, interrupted uploads, idempotent
deletes, paging for orphan reconciliation, signed URLs, configuration and timeouts. Error
messages must never contain credentials or object contents.

Optional live check against a real S3-compatible server (MinIO): set TEST_S3_ENDPOINT_URL,
TEST_S3_ACCESS_KEY_ID and TEST_S3_SECRET_ACCESS_KEY; it uses a throwaway bucket and removes
everything it creates.
"""
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import pytest
from botocore.exceptions import ConnectTimeoutError, EndpointConnectionError, ReadTimeoutError
from botocore.stub import ANY, Stubber

from app import storage as storage_module
from app.storage import (InMemoryObjectStorage, ObjectStorage, StorageError, UnconfiguredObjectStorage,
                         get_object_storage)

ENDPOINT = "http://storage.invalid:9000"
SECRET = "test-secret-key-never-shown"
KEY_ID = "test-access-key-id"
NOW = datetime(2026, 4, 30, 12, tzinfo=timezone.utc)


@pytest.fixture
def s3():
    store = ObjectStorage(ENDPOINT, "sales-images", KEY_ID, SECRET, "http://localhost:9000")
    with Stubber(store.client) as stub:
        yield store, stub
        stub.assert_no_pending_responses()


def _no_secrets(exc):
    text = f"{exc} {exc!r}"
    assert SECRET not in text and KEY_ID not in text


def test_client_uses_path_style_signing_and_bounded_timeouts():
    store = ObjectStorage(ENDPOINT, "sales-images", KEY_ID, SECRET)
    config = store.client.meta.config
    # max_attempts=2 retries means 3 attempts in total; botocore stores the total.
    assert (config.connect_timeout, config.read_timeout, config.retries["total_max_attempts"]) == (5, 15, 3)
    assert config.s3["addressing_style"] == "path" and config.signature_version == "s3v4"
    assert store.client.meta.endpoint_url == ENDPOINT == store.signer.meta.endpoint_url  # No public endpoint given.


def test_upload_checks_the_bucket_once_and_uses_random_image_keys(s3):
    store, stub = s3
    stub.add_response("head_bucket", {}, {"Bucket": "sales-images"})
    for _ in range(2):
        stub.add_response("put_object", {}, {"Bucket": "sales-images", "Key": ANY, "Body": b"jpeg", "ContentType": "image/jpeg"})
    keys = [store.put_object(b"jpeg", "image/jpeg") for _ in range(2)]
    assert keys[0] != keys[1]
    for key in keys:
        assert key.startswith("images/") and key.endswith(".jpg")
        assert UUID(key[len("images/"):-len(".jpg")]).version == 4  # Never derived from user input.


@pytest.mark.parametrize("code", ["404", "NoSuchBucket", "NotFound"])
def test_a_missing_bucket_is_created_on_first_upload(s3, code):
    store, stub = s3
    stub.add_client_error("head_bucket", service_error_code=code, http_status_code=404)
    stub.add_response("create_bucket", {}, {"Bucket": "sales-images"})
    stub.add_response("put_object", {}, {"Bucket": "sales-images", "Key": ANY, "Body": b"x", "ContentType": "image/jpeg"})
    assert store.put_object(b"x", "image/jpeg").startswith("images/")


def test_permission_failure_on_the_bucket_is_a_storage_error_without_secrets(s3):
    store, stub = s3
    stub.add_client_error("head_bucket", service_error_code="403", http_status_code=403)
    with pytest.raises(StorageError, match="^could not store object$") as caught:
        store.put_object(b"x", "image/jpeg")
    _no_secrets(caught.value)
    assert store._bucket_checked is False  # Checked again on the next upload, after the fix.


def test_permission_failure_on_upload(s3):
    store, stub = s3
    stub.add_response("head_bucket", {}, {"Bucket": "sales-images"})
    stub.add_client_error("put_object", service_error_code="AccessDenied", http_status_code=403)
    with pytest.raises(StorageError) as caught:
        store.put_object(b"x", "image/jpeg")
    _no_secrets(caught.value)


@pytest.mark.parametrize("failure", [
    EndpointConnectionError(endpoint_url=ENDPOINT),
    ConnectTimeoutError(endpoint_url=ENDPOINT),
    ReadTimeoutError(endpoint_url=ENDPOINT),  # An upload interrupted mid-transfer.
])
def test_outages_and_interrupted_uploads_become_storage_errors(failure, monkeypatch):
    store = ObjectStorage(ENDPOINT, "sales-images", KEY_ID, SECRET)
    store._bucket_checked = True

    def broken(**_):
        raise failure

    for method in ("put_object", "get_object", "delete_object"):
        monkeypatch.setattr(store.client, method, broken)
    with pytest.raises(StorageError, match="store"):
        store.put_object(b"x", "image/jpeg")
    with pytest.raises(StorageError, match="read"):
        store.get_object("images/a.jpg")
    with pytest.raises(StorageError, match="delete") as caught:
        store.delete_object("images/a.jpg")
    _no_secrets(caught.value)


def test_reading_a_stored_object_and_a_missing_one(s3):
    from io import BytesIO
    from botocore.response import StreamingBody
    store, stub = s3
    stub.add_response("get_object", {"Body": StreamingBody(BytesIO(b"jpeg-bytes"), 10)}, {"Bucket": "sales-images", "Key": "images/a.jpg"})
    stub.add_client_error("get_object", service_error_code="NoSuchKey", http_status_code=404)
    assert store.get_object("images/a.jpg") == b"jpeg-bytes"
    with pytest.raises(StorageError, match="could not read object"):
        store.get_object("images/missing.jpg")


def test_deleting_is_idempotent_and_a_refused_delete_is_reported(s3):
    store, stub = s3
    for _ in range(2):  # S3 answers 204 for a key that is already gone, so retries are safe.
        stub.add_response("delete_object", {}, {"Bucket": "sales-images", "Key": "images/a.jpg"})
    stub.add_client_error("delete_object", service_error_code="AccessDenied", http_status_code=403)
    store.delete_object("images/a.jpg")
    store.delete_object("images/a.jpg")
    with pytest.raises(StorageError, match="could not delete object"):
        store.delete_object("images/a.jpg")


def test_listing_pages_through_the_prefix_and_keeps_only_old_objects(s3):
    store, stub = s3
    old, young = NOW - timedelta(hours=2), NOW
    stub.add_response("head_bucket", {}, {"Bucket": "sales-images"})
    stub.add_response("list_objects_v2", {"IsTruncated": True, "NextContinuationToken": "page-2", "Contents": [
        {"Key": "images/old-1.jpg", "LastModified": old}, {"Key": "images/new.jpg", "LastModified": young}]},
        {"Bucket": "sales-images", "Prefix": "images/"})
    stub.add_response("list_objects_v2", {"IsTruncated": False},  # An empty page has no Contents.
                      {"Bucket": "sales-images", "Prefix": "images/", "ContinuationToken": "page-2"})
    assert store.list_keys("images/", NOW - timedelta(hours=1)) == ["images/old-1.jpg"]


def test_listing_failure_is_a_storage_error(s3):
    store, stub = s3
    stub.add_response("head_bucket", {}, {"Bucket": "sales-images"})
    stub.add_client_error("list_objects_v2", service_error_code="AccessDenied", http_status_code=403)
    with pytest.raises(StorageError, match="could not list objects"):
        store.list_keys("images/", NOW)


def test_signed_urls_use_the_public_endpoint_and_expire(s3):
    store, _ = s3
    url = urlparse(store.get_signed_url("images/a.jpg", expires_in=120))
    query = parse_qs(url.query)
    assert (url.scheme, url.netloc, url.path) == ("http", "localhost:9000", "/sales-images/images/a.jpg")
    assert query["X-Amz-Expires"] == ["120"] and SECRET not in url.query


def test_signing_failure_is_a_storage_error(s3, monkeypatch):
    store, _ = s3

    def broken(*_, **__):
        raise ValueError("bad key")

    monkeypatch.setattr(store.signer, "generate_presigned_url", broken)
    with pytest.raises(StorageError, match="could not sign URL"):
        store.get_signed_url("images/a.jpg")


def test_unconfigured_storage_refuses_photos_but_lists_nothing():
    store = UnconfiguredObjectStorage()
    for call in (lambda: store.put_object(b"x", "image/jpeg"), lambda: store.get_signed_url("k"),
                 lambda: store.get_object("k"), lambda: store.delete_object("k")):
        with pytest.raises(StorageError, match="not configured"):
            call()
    assert store.list_keys("images/", NOW) == []


S3_SETTINGS = ("S3_ENDPOINT_URL", "S3_BUCKET", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY")


@pytest.mark.parametrize("missing", [None, *S3_SETTINGS])
def test_storage_is_configured_only_when_every_setting_is_present(monkeypatch, missing):
    monkeypatch.setattr(storage_module, "_storage", None)
    for name in S3_SETTINGS:
        monkeypatch.setenv(name, {"S3_ENDPOINT_URL": ENDPOINT, "S3_ACCESS_KEY_ID": KEY_ID,
                                  "S3_SECRET_ACCESS_KEY": SECRET}.get(name, "sales-images"))
    monkeypatch.delenv("S3_PUBLIC_ENDPOINT_URL", raising=False)
    if missing:
        monkeypatch.setenv(missing, "")  # Render leaves an unset secret empty.
    store = get_object_storage()
    assert isinstance(store, UnconfiguredObjectStorage if missing else ObjectStorage)
    assert get_object_storage() is store  # One client per process.


def test_in_memory_double_simulates_each_outage():
    store = InMemoryObjectStorage()
    key = store.put_object(b"x", "image/jpeg")
    assert store.get_object(key) == b"x"
    with pytest.raises(StorageError):
        store.get_object("images/missing.jpg")
    for flag, call in (("fail_puts", lambda: store.put_object(b"x", "image/jpeg")),
                       ("fail_gets", lambda: store.get_object(key)),
                       ("fail_deletes", lambda: store.delete_object(key))):
        setattr(store, flag, True)
        with pytest.raises(StorageError):
            call()
        setattr(store, flag, False)
    store.delete_object(key)
    store.delete_object(key)  # Idempotent, like S3.
    assert store.objects == {} and store.deleted == [key, key]


@pytest.mark.skipif(not os.getenv("TEST_S3_ENDPOINT_URL"), reason="set TEST_S3_ENDPOINT_URL to run against a real S3-compatible server")
def test_live_s3_round_trip_with_a_throwaway_bucket():
    bucket = f"bodega-test-{uuid4().hex[:12]}"
    store = ObjectStorage(os.environ["TEST_S3_ENDPOINT_URL"], bucket, os.environ["TEST_S3_ACCESS_KEY_ID"],
                          os.environ["TEST_S3_SECRET_ACCESS_KEY"])
    try:
        key = store.put_object(b"\xff\xd8synthetic\xff\xd9", "image/jpeg")  # Creates the bucket.
        assert store.get_object(key) == b"\xff\xd8synthetic\xff\xd9"
        assert store.list_keys("images/", datetime.now(timezone.utc) + timedelta(minutes=1)) == [key]
        assert store.list_keys("images/", datetime.now(timezone.utc) - timedelta(hours=1)) == []
        with pytest.raises(StorageError):
            store.get_object(f"images/{uuid4()}.jpg")  # Missing object.
        store.delete_object(key)
        store.delete_object(key)  # Repeated delete succeeds.
        with pytest.raises(StorageError):
            store.get_object(key)
        wrong = ObjectStorage(os.environ["TEST_S3_ENDPOINT_URL"], bucket, "wrong-key-id", "wrong-secret")
        with pytest.raises(StorageError) as caught:
            wrong.get_object(key)  # Bad credentials are a storage error, not a crash.
        assert "wrong-secret" not in f"{caught.value!r}"
    finally:
        for leftover in store.list_keys("", datetime.now(timezone.utc) + timedelta(minutes=1)):
            store.delete_object(leftover)
        store.client.delete_bucket(Bucket=bucket)
