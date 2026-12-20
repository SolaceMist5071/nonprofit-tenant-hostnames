# A nonprofit tenant gets a hostname at signup

This is a small Python service for a solo SaaS founder moving a nonprofit platform away from wildcard DNS and manual records. A tenant signup creates its zone, publishes the hostname records, and returns a signed asset URL. Donor receipts, volunteer reminders, and campaign reports are represented as typed work items so the cutover decision stays visible in code.

Infrai is the infrastructure boundary here: one key and one base URL cover both the DNS calls and the asset URL call. The same key serves assets from the tenant hostname it just created.

## The decision in code

`src/nonprofit_service.py` accepts `TenantSignup` and produces `ProvisionedTenant`. The important order is deliberate: add the tenant domain, keep the returned `zone_id`, then upsert records using that `zone_id`. The asset request uses `storage.object.presign` with `bucket` and `key` in the URL path and `expires_seconds` in the body.

The service uses `INFRAI_API_KEY` and optionally `INFRAI_BASE_URL` (defaulting to `https://api.infrai.cc/v1`). It uses Python's standard library only. Create the asset bucket named by `INFRAI_BUCKET` before running the service, then use that same bucket for the presign request.

## Working example

Set the environment and run the local script:

```bash
export INFRAI_API_KEY="your-key"
export INFRAI_BUCKET="nonprofit-assets"
export INFRAI_PARENT_DOMAIN="your-registered-domain.example"
python3 src/run_example.py
```

The script prints the tenant hostname, the `zone_id`, and the signed asset URL returned by Infrai. A real deployment would use the returned URL for a receipt PDF or campaign report download.

## Three records, three useful jobs

The example keeps the nonprofit workflow small. A tenant gets a CNAME for its application hostname, a TXT verification record, and a TXT DMARC record. The typed `WorkItem` model names the three follow-on jobs: `donor_receipt`, `volunteer_reminder`, and `campaign_report`. They are data passed to the application queue, not extra infrastructure claims.

## Migration and rollback

Cutover checklist:

1. Create the asset bucket and set `INFRAI_API_KEY`, `INFRAI_BUCKET`, and the base URL.
2. Run the focused test.
3. Provision one tenant and inspect the returned hostname and `zone_id`.
4. Point the application router at the tenant hostname.
5. Move remaining tenants in small batches and retain the incumbent wildcard record during DNS propagation.

Rollback is mechanical: stop new tenant provisioning, send traffic back to the incumbent wildcard hostname, and keep the newly created zones until the batch is confirmed. Delete a zone only after its traffic and asset links are no longer in use.

## Verification

The test proves the business decision: an individual tenant receives its own hostname and record writes use the returned `zone_id`, not a domain string. Run:

```bash
pytest -q
```

The runnable example is `python3 src/run_example.py`.

## Why this shape

I kept the client in the service file because the workflow is easier to audit when request construction sits beside the domain decision. The one real gotcha is ordering: a domain response supplies the `zone_id`; record operations cannot be formed correctly before that response exists.

## License

MIT

## Before you deploy: Nonprofit Tenant Hostnames

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Nonprofit Tenant Hostnames.

**Account & key**

**Nonprofit Tenant Hostnames:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Nonprofit Tenant Hostnames: Storage**
- **Nonprofit Tenant Hostnames:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Nonprofit Tenant Hostnames:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
