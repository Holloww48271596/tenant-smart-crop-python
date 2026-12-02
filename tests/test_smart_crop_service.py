import json

from src.smart_crop_service import CropRequest, InfraiClient, choose_aspects


def test_unknown_aspect_is_removed_and_default_is_deterministic():
    request = CropRequest("tenant-a", "hero.jpg", "bytes", ("2:1", "16:9"))
    assert choose_aspects(request) == ("16:9",)
    assert choose_aspects(CropRequest("tenant-a", "hero.jpg", "bytes", ("2:1",))) == ("1:1",)


def test_client_decodes_business_envelope_before_http_status():
    class Response:
        status = 200

        def read(self):
            return json.dumps({"ok": True, "data": {"image": "img"}}).encode()

    client = InfraiClient("from-test", opener=lambda request: Response())
    assert client.request("POST", "/v1/image/smart_crop", {"image": "img", "aspect": "1:1"})["ok"]
