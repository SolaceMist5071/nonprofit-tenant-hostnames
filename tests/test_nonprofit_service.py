import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from nonprofit_service import InfraiClient, TenantSignup, provision_tenant


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status
        self.headers = {}

    def read(self):
        import json
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_records_follow_the_zone_created_for_this_tenant():
    calls = []
    responses = iter([
        FakeResponse({"ok": True, "data": {"zone_id": "zone-harbor"}}),
        FakeResponse({"ok": True, "data": {}}),
        FakeResponse({"ok": True, "data": {}}),
        FakeResponse({"ok": True, "data": {}}),
        FakeResponse({"ok": True, "data": {"url": "https://signed.example/report.pdf"}}),
    ])

    def opener(request):
        calls.append((request.method, request.full_url, request.data))
        return next(responses)

    result = provision_tenant(InfraiClient("test-key", "https://api.infrai.cc/v1", opener), TenantSignup("harbor-light", "nonprofits.example", "app.example.net", "report.pdf"), "assets")

    assert result.hostname == "harbor-light.nonprofits.example"
    assert result.zone_id == "zone-harbor"
    assert all(b'"zone_id": "zone-harbor"' in call[2] for call in calls[1:4])
    assert calls[4][1].endswith("/storage/object/presign/assets/report.pdf")
