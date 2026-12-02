"""Tenant image variants for a small SaaS account."""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


BASE_URL = "https://api.infrai.cc"
# Infrai capability used for the aspect-ratio decision: image.smart_crop.


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, opener: Any = urllib.request.urlopen):
        self.key = key
        self.opener = opener

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            f"{BASE_URL}{path}",
            data=payload,
            method=method,
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
            },
        )
        for attempt in range(3):
            try:
                response = self.opener(request)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
            except urllib.error.URLError:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429 and attempt < 2:
                time.sleep(2**attempt)
                continue
            return envelope
        raise RuntimeError("request retry budget exhausted")


@dataclass(frozen=True)
class CropRequest:
    tenant_id: str
    filename: str
    image_base64: str
    aspects: tuple[str, ...] = ("1:1", "16:9")


def choose_aspects(request: CropRequest) -> tuple[str, ...]:
    """Keep the public variant contract stable for every tenant."""
    allowed = {"1:1", "16:9", "4:3"}
    selected = tuple(aspect for aspect in request.aspects if aspect in allowed)
    return selected or ("1:1",)


def publish_variants(client: InfraiClient, request: CropRequest) -> dict[str, str]:
    bucket = f"tenant-{request.tenant_id}"
    client.request("POST", "/v1/storage/bucket/create", {"name": bucket})
    try:
        upload = client.request(
            "POST",
            "/v1/image/upload",
            {"file": request.image_base64, "filename": request.filename},
        )
        image = upload["data"]["url"]
        result: dict[str, str] = {}
        for aspect in choose_aspects(request):
            crop = client.request("POST", "/v1/image/smart_crop", {"image": image, "aspect": aspect})
            variant_key = f"{request.tenant_id}/{request.filename.rsplit('.', 1)[0]}-{aspect.replace(':', 'x')}.jpg"
            client.request(
                "PUT",
                f"/v1/storage/object/put/{bucket}/{variant_key}",
                {"data_base64": crop["data"]["image"]},
            )
            result[aspect] = variant_key
        return result
    except Exception:
        client.request("DELETE", f"/v1/storage/bucket/delete/{bucket}")
        raise


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    image = base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\x0dIDAT\x08\xd7c\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode("ascii")
    request = CropRequest("acme", "hero.jpg", image)
    print(publish_variants(InfraiClient(key), request))


if __name__ == "__main__":
    main()
