"""Generate the local Keycloak realm from corpus/data/users.json (same personas the tests use).

LOCAL DEV ONLY: every user gets the password below, and the client allows the password grant so scripts
can fetch tokens. The AWS deployment uses Cognito with real sign-in, never this file.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEV_PASSWORD = "larkspur-dev"
CLIENT = "larkspur-assistant"
ROLES = ["handler", "senior_handler", "compliance", "admin"]


def attr_mapper(name, json_type="String", multivalued=False):
    return {"name": name, "protocol": "openid-connect", "protocolMapper": "oidc-usermodel-attribute-mapper",
            "config": {"user.attribute": name, "claim.name": name, "jsonType.label": json_type,
                       "multivalued": str(multivalued).lower(), "access.token.claim": "true",
                       "id.token.claim": "true", "userinfo.token.claim": "true"}}


def user_profile():
    perm = {"view": ["admin", "user"], "edit": ["admin"]}
    attrs = [{"name": n, "displayName": n, "permissions": perm, "multivalued": False}
             for n in ("username", "email", "firstName", "lastName")]
    return json.dumps({"unmanagedAttributePolicy": "ADMIN_EDIT", "attributes": attrs, "groups": []})


def main():
    users = json.loads((ROOT / "corpus" / "data" / "users.json").read_text())
    realm = {
        "realm": "larkspur", "enabled": True, "displayName": "Larkspur Assurance (fictional)",
        "accessTokenLifespan": 900, "sslRequired": "external",
        "roles": {"realm": [{"name": r} for r in ROLES]},
        "clients": [{
            "clientId": CLIENT, "publicClient": True, "standardFlowEnabled": True,
            "directAccessGrantsEnabled": True, "redirectUris": ["http://localhost:8010/*"], "webOrigins": ["+"],
            "attributes": {"pkce.code.challenge.method": "S256"},
            "protocolMappers": [
                {"name": "audience", "protocol": "openid-connect", "protocolMapper": "oidc-audience-mapper",
                 "config": {"included.client.audience": CLIENT, "access.token.claim": "true",
                            "id.token.claim": "true"}},
                attr_mapper("countries", multivalued=True), attr_mapper("teams", multivalued=True),
                attr_mapper("authority_eur", "int"), attr_mapper("clearance"),
            ],
        }],
        "components": {"org.keycloak.userprofile.UserProfileProvider": [{
            "providerId": "declarative-user-profile", "subComponents": {},
            "config": {"kc.user.profile.config": [user_profile()]}}]},
        "users": [],
    }
    for u in users:
        attrs = {"authority_eur": [str(u["authority_eur"])], "clearance": [u["clearance"]]}
        if u["countries"]:
            attrs["countries"] = u["countries"]
        if u["teams"]:
            attrs["teams"] = u["teams"]
        realm["users"].append({
            "id": u["sub"], "username": u["sub"], "enabled": True, "emailVerified": True,
            "email": f"{u['sub']}@larkspur.invalid", "firstName": u["name"], "lastName": "(synthetic)",
            "credentials": [{"type": "password", "value": DEV_PASSWORD, "temporary": False}],
            "realmRoles": u["roles"], "attributes": attrs,
        })
    out = ROOT / "infra" / "keycloak" / "larkspur-realm.json"
    out.write_text(json.dumps(realm, indent=2) + "\n")
    print(f"wrote {out} with {len(users)} users")


if __name__ == "__main__":
    main()
