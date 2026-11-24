import base64
import io
import logging
from datetime import timedelta
from urllib.parse import urlparse

from minio import Minio

log = logging.getLogger(__name__)
_REGION = "us-east-1"


def _client(endpoint: str, access_key: str, secret_key: str) -> Minio:
    u = urlparse(endpoint if "://" in endpoint else f"http://{endpoint}")
    return Minio(u.netloc, access_key=access_key, secret_key=secret_key,
                 secure=u.scheme == "https", region=_REGION)


class MinioPhotoStorage:
    """S3-compatible storage. Uploads go through the internal endpoint; presigned URLs are
    signed for the public endpoint so the browser loads photos directly (no API hop)."""

    def __init__(self, endpoint: str, public_endpoint: str, access_key: str, secret_key: str,
                 bucket: str, url_ttl: timedelta = timedelta(minutes=15)) -> None:
        self._client = _client(endpoint, access_key, secret_key)
        self._signer = _client(public_endpoint or endpoint, access_key, secret_key)
        self._bucket = bucket
        self._ttl = url_ttl

    def ensure_bucket(self) -> None:
        if not self._client.bucket_exists(self._bucket):
            self._client.make_bucket(self._bucket)
            log.info("Created bucket %s", self._bucket)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(self._bucket, key, io.BytesIO(data), len(data), content_type=content_type)

    def url(self, key: str) -> str:
        return self._signer.presigned_get_object(self._bucket, key, expires=self._ttl)


class InMemoryPhotoStorage:
    """Used by tests and by a local run without MinIO: URLs are data: URIs."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    def url(self, key: str) -> str:
        data, content_type = self.objects[key]
        return f"data:{content_type};base64,{base64.b64encode(data).decode()}"
