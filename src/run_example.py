import os

from nonprofit_service import TenantSignup, client_from_environment, provision_tenant


def main() -> None:
    parent_domain = os.environ.get("INFRAI_PARENT_DOMAIN")
    if not parent_domain:
        raise RuntimeError("INFRAI_PARENT_DOMAIN is required")
    signup = TenantSignup("harbor-light", parent_domain, "app.example.net", "harbor-light/report.pdf")
    result = provision_tenant(client_from_environment(), signup, os.environ.get("INFRAI_BUCKET", "nonprofit-assets"))
    print({"hostname": result.hostname, "zone_id": result.zone_id, "asset_url": result.asset_url})


if __name__ == "__main__":
    main()
