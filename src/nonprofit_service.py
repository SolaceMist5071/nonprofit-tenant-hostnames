"""Tenant hostname provisioning for a small nonprofit SaaS."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping


class InfraiError(RuntimeError):
    """An accepted HTTP response whose application envelope is not ok."""

    def __init__(self, code: str, detail: Mapping[str, Any], status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class TenantSignup:
    slug: str
    parent_domain: str
    application_target: str
    asset_key: str


@dataclass(frozen=True)
class WorkItem:
    kind: str
    tenant_slug: str
    recipient: str


@dataclass(frozen=True)
class ProvisionedTenant:
    hostname: str
    zone_id: str
    asset_url: str
    work_items: tuple[WorkItem, ...]


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc/v1", opener: Any = urllib.request.urlopen) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.opener = opener

    def _request(self, method: str, path: str, body: Mapping[str, Any] | None = None, query: Mapping[str, str] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=payload, method=method)
        request.add_header("Authorization", f"Bearer {self.api_key}")
        request.add_header("Content-Type", "application/json")
        for attempt in range(4):
            try:
                with self.opener(request) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                status = exc.code
                envelope = json.loads(exc.read().decode("utf-8"))
            if status == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After", "") if "response" in locals() else ""
                delay = float(retry_after) if retry_after.isdigit() else 2**attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise InfraiError("RATE_LIMITED", {"message": "retry budget exhausted"}, 429)

    def add_domain(self, domain: str) -> dict[str, Any]:
        return self._request("POST", "/dns/domain/add", {"domain": domain})

    def upsert_record(self, zone_id: str, record_type: str, name: str, content: str, metadata: Mapping[str, Any]) -> dict[str, Any]:
        return self._request("PUT", "/dns/record/upsert", {"zone_id": zone_id, "record_type": record_type, "name": name, "content": content, "metadata": metadata})

    def presign_asset(self, bucket: str, key: str) -> dict[str, Any]:
        path = f"/storage/object/presign/{urllib.parse.quote(bucket, safe='')}/{urllib.parse.quote(key, safe='')}"
        return self._request("POST", path, {"op": "put", "expires_seconds": 900, "content_type": "application/pdf", "idempotency_key": f"asset:{key}"})


def _data(envelope: Mapping[str, Any]) -> Mapping[str, Any]:
    value = envelope.get("data")
    if not isinstance(value, Mapping):
        raise ValueError("Infrai returned no data")
    return value


def provision_tenant(client: InfraiClient, signup: TenantSignup, bucket: str) -> ProvisionedTenant:
    hostname = f"{signup.slug}.{signup.parent_domain}"
    zone = _data(client.add_domain(signup.parent_domain))
    zone_id = str(zone["zone_id"])
    metadata = {"tenant_slug": signup.slug}
    client.upsert_record(zone_id, "CNAME", "@", signup.application_target, metadata)
    client.upsert_record(zone_id, "TXT", "_verify", f"tenant={signup.slug}", metadata)
    client.upsert_record(zone_id, "TXT", "_dmarc", "v=DMARC1; p=none", metadata)
    asset = _data(client.presign_asset(bucket, signup.asset_key))
    work_items = (
        WorkItem("donor_receipt", signup.slug, "donor@example.org"),
        WorkItem("volunteer_reminder", signup.slug, "volunteer@example.org"),
        WorkItem("campaign_report", signup.slug, "director@example.org"),
    )
    return ProvisionedTenant(hostname, zone_id, str(asset["url"]), work_items)


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key, base_url=os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc/v1"))
